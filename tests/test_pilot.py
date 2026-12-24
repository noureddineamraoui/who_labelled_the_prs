"""End-to-end check on made-up data. Run: python -m pytest -q tests

No real pull request or label is used here, so nothing below is a result.
"""
import importlib.util, json, subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
REPO = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(REPO))
from labelaudit.blind import blind_text, blind_title
from labelaudit.common import RULE_REASON, TYPES, label_source, load_config, rule_label


def mod(n):
    s = importlib.util.spec_from_file_location(n, REPO / "scripts" / f"{n}.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


@pytest.mark.parametrize("title,label,source", [
    ("fix(auth): null token", "fix", "prefix"), ("feat!: new API", "feat", "prefix"),
    ("Fix login bug", "fix", "bare_word"), ("Build user dashboard", "build", "bare_word"),
    ("Fixes crash", None, "llm"), ("Add dark mode", None, "llm"), ("", None, "llm"), (None, None, "llm")])
def test_title_rule(title, label, source):
    assert rule_label(title) == label and label_source(title) == source


def test_blinding():
    assert blind_title("fix(ui): cursor jumps") == "cursor jumps"
    t = blind_text("Fixes the cursor position.\n🤖 Generated with [Claude Code](x)\nCo-Authored-By: Claude\nWritten by Devin")
    assert "cursor position" in t and "Claude" not in t and "Devin" not in t


def fake_tables(d, rng, n=6000):
    d.mkdir(parents=True)
    names = [f"https://api.github.com/repos/org/repo{i}" for i in range(300)]
    pd.DataFrame({"id": range(300), "url": names, "stars": rng.integers(101, 5000, 300)}).to_parquet(d / "repository.parquet")
    for g, pre, start in (("agent", "", 1), ("human", "human_", 10**6)):
        kind = rng.choice(["prefix", "bare", "llm"], n, p=[.35, .25, .4] if g == "agent" else [.5, .1, .4])
        typ = rng.choice(["feat", "fix", "docs", "refactor", "chore"], n)
        title = [f"{t}: change {i} </script>" if k == "prefix" else f"{t.capitalize()} thing {i}" if k == "bare" else f"Update thing {i}"
                 for i, (k, t) in enumerate(zip(kind, typ))]
        ids = np.arange(start, start + n)
        pr = pd.DataFrame({"id": ids, "number": ids, "title": title, "body": "Body <b>x</b>\nGenerated with Devin", "agent": "Devin" if g == "agent" else "Human",
                           "repo_url": rng.choice(names, n), "html_url": "", "created_at": "", "merged_at": None, "state": "closed"})
        pr.to_parquet(d / f"{pre}pull_request.parquet")
        pd.DataFrame({"id": ids, "type": typ, "title": title, "reason": np.where(kind == "llm", "guess", RULE_REASON)}).to_parquet(d / f"{pre}pr_task_type.parquet")


def run(script, root, *a):
    r = subprocess.run([sys.executable, str(REPO / "scripts" / script), "--root", str(root), *a], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


@pytest.fixture()
def root(tmp_path, monkeypatch):
    frozen = REPO / "splits" / "pilot_sample.csv"; keep = frozen.read_bytes() if frozen.exists() else None
    if keep: frozen.unlink()
    fake_tables(tmp_path / "data" / "aidev_v3", np.random.default_rng(0))
    yield tmp_path
    frozen.unlink(missing_ok=True)
    if keep: frozen.write_bytes(keep)


def test_end_to_end(root):
    o = run("01_sample.py", root); assert "equals the rule's label for 100.0%" in o
    first = pd.read_csv(root / "data" / "pilot_sample.csv")
    assert "already frozen" in run("01_sample.py", root)
    assert first.equals(pd.read_csv(root / "data" / "pilot_sample.csv"))
    # Pretend GitHub: every tenth pull request is gone, so replacements must be used.
    c = root / "data" / "diffs"; c.mkdir()
    for k, i in enumerate(first["id"]):
        ok = {"status": "ok", "more_files": False, "files": [{"filename": "a.py", "status": "modified", "additions": 1, "deletions": 1, "patch": "@@\n-a\n+b </script>"}]}
        (c / f"{i}.json").write_text(json.dumps(ok if k % 10 else {"status": "gone_404"}))
    run("02_fetch_diffs.py", root)
    items = pd.read_csv(root / "data" / "pilot_items.csv"); cfg = load_config()
    assert (items[items.part == "pilot"].groupby("stratum").size() == cfg["pilot_per_stratum"]).all()
    run("03_build_labeller.py", root)
    page = (root / "outputs" / "pilot_labeller_A.html").read_text()
    data = page.split('type="application/json">')[1].split("</script>")[0]
    assert len(json.loads(data)["items"]) == 6 * cfg["pilot_per_stratum"]
    assert '"stratum"' not in data and "github.com" not in data and "Devin" not in data
    # Two made-up labellers: 20% of AIDev labels wrong, labellers agree on 90%.
    bl = mod("03_build_labeller"); df = bl.load(root / "data"); df = df[df.part == "pilot"]; rng = np.random.default_rng(1)
    truth = [t if rng.random() > .2 else rng.choice([x for x in TYPES if x != t]) for t in df["type"]]
    L = root / "data" / "labels"; L.mkdir()
    def save(name, types):
        pd.DataFrame({"id": [bl.code(i) for i in df["id"]], "type": types, "second": "", "mixed": "false", "unsure": "false",
                      "guessed_author": "false", "note": "", "seconds": 120}).to_csv(L / name, index=False)
    save("pilot_A.csv", truth); save("pilot_B.csv", [t if rng.random() > .1 else "other" for t in truth])
    run("04_agreement.py", root); assert (root / "outputs" / "pilot_disagreements.html").exists()
    save("pilot_final.csv", truth)
    assert "Decision: CONTINUE" in run("05_report.py", root)
    s = pd.read_csv(root / "outputs" / "pilot_scored.csv")
    est = (s.w * s.lenient).sum() / s.w.sum(); assert .12 < est < .28


def test_decisions():
    d, cfg = mod("05_report").decide, load_config()
    assert d(.5, .3, .2, cfg)[0].startswith("REDEFINE") and d(.7, .04, .02, cfg)[0] == "STOP"
    assert d(.7, .2, .1, cfg)[0] == "CONTINUE" and d(.7, .08, .03, cfg)[0] == "NOT CLEAR YET"
