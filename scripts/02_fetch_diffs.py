"""Fetch changed files for sampled pull requests from the GitHub API.

Both groups use the same source, because AIDev has diffs for agents only.
Set GITHUB_TOKEN (a token with no scopes is enough): 5,000 requests an hour instead of 60.
"""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import json, os, re, time
import pandas as pd, requests
from labelaudit.common import dirs, load_config, parser

REPO_URL = re.compile(r"^https://(?:api\.github\.com/repos|github\.com)/([\w.-]+)/([\w.-]+?)/?$")


def fetch(session, repo_url, number, tries=6):
    m = REPO_URL.match(str(repo_url))
    if not m:
        return {"status": "bad_repo_url"}
    url = f"https://api.github.com/repos/{m[1]}/{m[2]}/pulls/{int(number)}/files"
    for k in range(tries):
        try:
            r = session.get(url, params={"per_page": 100}, timeout=30)
        except requests.RequestException:
            time.sleep(2 ** k); continue
        if r.status_code == 200:
            files = [{x: f.get(x) for x in ("filename", "status", "additions", "deletions", "patch")} for f in r.json()]
            return {"status": "ok" if files else "empty", "more_files": "next" in r.links, "files": files}
        if r.status_code in (404, 410, 451):
            return {"status": f"gone_{r.status_code}"}
        if r.status_code == 401:
            sys.exit("GitHub refused the token. Check GITHUB_TOKEN.")
        if r.status_code in (403, 429):
            if r.headers.get("x-ratelimit-remaining") == "0":
                wait = max(5, int(r.headers.get("x-ratelimit-reset", 0)) - int(time.time()) + 5)
            else:
                wait = int(r.headers.get("retry-after", 30 * (k + 1)))
            print(f"  rate limit: waiting {wait}s", flush=True); time.sleep(wait); continue
        time.sleep(2 ** k)
    return {"status": "failed"}


if __name__ == "__main__":
    a = parser(__doc__).parse_args(); cfg = load_config(); data, _ = dirs(a.root)
    cache = data / "diffs"; cache.mkdir(exist_ok=True)
    s = pd.read_csv(data / "pilot_sample.csv")
    ses = requests.Session(); ses.headers["Accept"] = "application/vnd.github+json"
    if os.environ.get("GITHUB_TOKEN"):
        ses.headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    else:
        print("No GITHUB_TOKEN: limited to 60 requests an hour.")
    chosen, log = [], []
    for stratum, q in s.sort_values("order").groupby("stratum"):
        for part, need in (("calibration", cfg["calibration_per_stratum"]), ("pilot_queue", cfg["pilot_per_stratum"])):
            got = 0
            for r in q[q["part"] == part].itertuples():
                if got >= need:
                    break
                f = cache / f"{r.id}.json"
                d = json.loads(f.read_text()) if f.exists() else fetch(ses, r.repo_url, r.number)
                if d["status"] != "failed":
                    f.write_text(json.dumps(d))
                log.append({"id": r.id, "stratum": stratum, "part": part, "status": d["status"]})
                if d["status"] == "failed":
                    sys.exit(f"Could not reach GitHub for {r.id}. Run this script again: finished ones are kept.")
                if d["status"] == "ok":
                    got += 1
                    chosen.append({"id": r.id, "part": "calibration" if part == "calibration" else "pilot"})
            print(f"{stratum:18s} {part:12s} {got}/{need}")
    pd.DataFrame(log).to_csv(data / "fetch_log.csv", index=False)
    out = s.drop(columns="part").merge(pd.DataFrame(chosen), on="id")
    out.to_csv(data / "pilot_items.csv", index=False)
    lg = pd.DataFrame(log)
    print("\nUnavailable pull requests by stratum (report these in the paper):")
    print(pd.crosstab(lg["stratum"], lg["status"]).to_string())
