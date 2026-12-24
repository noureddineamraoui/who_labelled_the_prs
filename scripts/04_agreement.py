"""Agreement between the two labellers, then a page with only their disagreements."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import importlib.util, json
import numpy as np, pandas as pd
from sklearn.metrics import cohen_kappa_score
from labelaudit.common import COARSE, TYPES, UNCLEAR, dirs, load_config, parser


def read_labels(path):
    d = pd.read_csv(path, dtype=str, keep_default_na=False)
    bad = set(d["type"]) - set(TYPES) - {UNCLEAR}
    if bad or d["id"].duplicated().any():
        raise SystemExit(f"{path.name}: unknown types {bad} or repeated items")
    return d.set_index("id")


def kappa(a, b, n=2000, seed=1):
    a, b = np.asarray(a), np.asarray(b); rng = np.random.default_rng(seed)
    k = cohen_kappa_score(a, b); bs = []
    for _ in range(n):
        i = rng.integers(0, len(a), len(a))
        if len(set(a[i]) | set(b[i])) > 1:
            bs.append(cohen_kappa_score(a[i], b[i]))
    return k, *np.nanpercentile(bs, [2.5, 97.5])


if __name__ == "__main__":
    p = parser(__doc__); p.add_argument("--part", choices=["calibration", "pilot"], default="pilot")
    a = p.parse_args(); data, out = dirs(a.root)
    spec = importlib.util.spec_from_file_location("bl", __import__("pathlib").Path(__file__).with_name("03_build_labeller.py"))
    bl = importlib.util.module_from_spec(spec); spec.loader.exec_module(bl)
    A, B = (read_labels(data / "labels" / f"{a.part}_{w}.csv") for w in "AB")
    df = bl.load(data); df = df[df["part"] == a.part]; df["code"] = df["id"].map(bl.code)
    missing = {w: len(set(df["code"]) - set(d.index)) for w, d in (("A", A), ("B", B))}
    if any(missing.values()):
        raise SystemExit(f"Labels still missing: {missing}")
    A, B = A.loc[df["code"]], B.loc[df["code"]]
    k, lo, hi = kappa(A["type"], B["type"])
    kc, lc, hc = kappa(A["type"].map(COARSE), B["type"].map(COARSE))
    same = A["type"].values == B["type"].values
    res = {"part": a.part, "n": len(df), "raw_agreement": float(same.mean()), "kappa": k, "kappa_low": lo, "kappa_high": hi,
           "kappa_coarse": kc, "kappa_coarse_low": lc, "kappa_coarse_high": hc, "disagreements": int((~same).sum()),
           "minutes_per_item": {w: round(float(d["seconds"].astype(float).median()) / 60, 2) for w, d in (("A", A), ("B", B))},
           "guessed_author": {w: float((d["guessed_author"] == "true").mean()) for w, d in (("A", A), ("B", B))}}
    (out / f"agreement_{a.part}.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
    print("\nMost frequent disagreements:")
    pr = pd.Series([" / ".join(sorted(x)) for x in zip(A["type"][~same], B["type"][~same])])
    print(pr.value_counts().head(8).to_string() if len(pr) else "none")
    items = []
    for r, s, x, y in zip(df.itertuples(), same, A.itertuples(), B.itertuples()):
        if not s:
            prior = [f"Labeller {w}: {v.type}" + (f" (second: {v.second})" if v.second else "") + (f". {v.note}" if v.note else "")
                     for w, v in (("A", x), ("B", y))]
            items.append(bl.item(r, json.loads((data / "diffs" / f"{r.id}.json").read_text()), prior))
    if items:
        bl.write(out / f"{a.part}_disagreements.html", items, f"{a.part}_final", f"{a.part.capitalize()}: agree on a final type")
