"""Write one offline labelling page per labeller, with author and AIDev label hidden."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import hashlib, json
import numpy as np, pandas as pd
from labelaudit.blind import blind_text, blind_title
from labelaudit.common import REPO, TYPES, UNCLEAR, dirs, load_config, parser

MAX_FILES, MAX_LINES, MAX_BODY = 40, 160, 8000
HELP = {**TYPES, UNCLEAR: "The change cannot be understood from what is shown"}


def item(row, diff, prior=None):
    files, shown = diff["files"], []
    cut = []
    for f in files[:MAX_FILES]:
        lines = (f.get("patch") or "").split("\n")
        if len(lines) > MAX_LINES:
            lines = lines[:MAX_LINES] + [f"... {len(lines) - MAX_LINES} more lines not shown"]
        shown.append({**{k: f.get(k) for k in ("filename", "status", "additions", "deletions")},
                      "patch": "\n".join(lines)})
    if len(files) > MAX_FILES or diff.get("more_files"):
        more = "more than 100" if diff.get("more_files") else str(len(files))
        cut.append(f"This pull request changes {more} files; the first {len(shown)} are shown.")
    body = blind_text(row.body)
    if len(body) > MAX_BODY:
        body = body[:MAX_BODY] + "\n... description cut here"
    # A short code replaces the pull request id, so nobody looks it up by accident.
    out = {"id": code(row.id), "title": blind_title(row.title), "body": body, "files": shown, "cut": " ".join(cut)}
    if prior:
        out["prior"] = prior
    return out


def code(pr_id):
    return "P" + hashlib.sha256(f"who-labelled:{int(pr_id)}".encode()).hexdigest()[:10]


def write(path, items, sheet, heading):
    payload = json.dumps({"items": items, "types": HELP, "sheet": sheet, "heading": heading},
                         ensure_ascii=False).replace("<", "\\u003c")
    html = (REPO / "labelaudit" / "labeller.html").read_text(encoding="utf-8").replace("__DATA__", payload)
    path.write_text(html, encoding="utf-8")
    print(f"{path.name}: {len(items)} items, {path.stat().st_size / 1e6:.1f} MB")


def load(data):
    it = pd.read_csv(data / "pilot_items.csv")
    pop = pd.read_parquet(data / "pilot_population.parquet")[["id", "title", "body", "type"]]
    return it.merge(pop, on="id", validate="one_to_one")


if __name__ == "__main__":
    a = parser(__doc__).parse_args(); cfg = load_config(); data, out = dirs(a.root)
    df = load(data)
    df["code"] = df["id"].map(code)
    assert df["code"].is_unique
    df[["code", "id"]].to_csv(data / "item_codes.csv", index=False)
    for who, off in (("A", 1), ("B", 2)):
        for part in ("calibration", "pilot"):
            sub = df[df["part"] == part]
            order = np.random.default_rng(cfg["seed"] + off).permutation(len(sub))
            items = [item(r, json.loads((data / "diffs" / f"{r.id}.json").read_text()))
                     for r in sub.iloc[order].itertuples()]
            write(out / f"{part}_labeller_{who}.html", items, f"{part}_{who}", f"{part.capitalize()}: labeller {who}")
