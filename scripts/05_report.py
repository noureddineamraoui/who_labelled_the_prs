"""Measure error in the AIDev labels and apply the stop rule."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import importlib.util, json
from pathlib import Path
import numpy as np, pandas as pd
from labelaudit.common import COARSE, SOURCES, UNCLEAR, dirs, load_config, parser


def load_mod(name):
    s = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def gold(A, B, final):
    """Agreed type, else the type settled together. Second types from anyone count as defensible."""
    rows = []
    for c in A.index:
        a, b = A.loc[c], B.loc[c]
        if a["type"] == b["type"]:
            t, extra = a["type"], {a["second"], b["second"]}
        else:
            f = final.loc[c]; t, extra = f["type"], {f["second"]}
        rows.append({"code": c, "gold": t, "ok": {t} | (extra - {""})})
    return pd.DataFrame(rows)


def rate(d, col, mask=None):
    """Stratified estimate of a share: strata are weighted back to their size in AIDev."""
    m = np.ones(len(d), bool) if mask is None else d[mask].to_numpy()
    w = d["w"].to_numpy() * m
    return float((w * d[col].to_numpy()).sum() / w.sum()) if w.sum() else np.nan


def boot(d, f, n=4000, seed=1):
    rng = np.random.default_rng(seed)
    g = [np.flatnonzero(d["stratum"].to_numpy() == s) for s in d["stratum"].unique()]
    v = [f(d.iloc[np.concatenate([i[rng.integers(0, len(i), len(i))] for i in g])]) for _ in range(n)]
    v = np.array(v, float); v = v[np.isfinite(v)]
    return tuple(np.percentile(v, [2.5, 97.5])) if len(v) else (np.nan, np.nan)


def prepare(df, g, core):
    d = df.merge(g, on="code", validate="one_to_one")
    n_unclear = int((d["gold"] == UNCLEAR).sum())
    d = d[d["gold"] != UNCLEAR].copy()
    d["w"] = d["N_stratum"] / d.groupby("stratum")["id"].transform("size")
    d["strict"] = d["type"] != d["gold"]
    d["lenient"] = [t not in ok for t, ok in zip(d["type"], d["ok"])]
    d["coarse"] = [COARSE.get(t, t) not in {COARSE[x] for x in ok} for t, ok in zip(d["type"], d["ok"])]
    d["core"] = d["type"].isin(core) | d["gold"].isin(core)
    return d, n_unclear


def decide(kappa, est, lo, cfg):
    if kappa < cfg["min_kappa"]:
        return "REDEFINE THE TYPES", "The two labellers do not agree well enough to judge the AIDev labels."
    if est <= cfg["min_disagreement"]:
        return "STOP", "The labels are accurate enough that little is left to correct."
    if lo > cfg["min_disagreement"]:
        return "CONTINUE", "The error is clearly above the limit set in advance."
    return "NOT CLEAR YET", "The estimate is above the limit, but the interval still includes it. Label the reserve items."


if __name__ == "__main__":
    a = parser(__doc__).parse_args(); cfg = load_config(); data, out = dirs(a.root)
    bl, ag = load_mod("03_build_labeller"), load_mod("04_agreement")
    A, B = (ag.read_labels(data / "labels" / f"pilot_{w}.csv") for w in "AB")
    df = bl.load(data); df = df[df["part"] == "pilot"].copy(); df["code"] = df["id"].map(bl.code)
    A, B = A.loc[df["code"]], B.loc[df["code"]]
    need = [c for c in A.index if A.loc[c, "type"] != B.loc[c, "type"]]
    fp = data / "labels" / "pilot_final.csv"
    final = ag.read_labels(fp) if fp.exists() else pd.DataFrame(columns=["type", "second"])
    if set(need) - set(final.index):
        raise SystemExit(f"{len(set(need) - set(final.index))} disagreements still have no final type in pilot_final.csv")
    d, n_unclear = prepare(df, gold(A, B, final), cfg["core_types"])
    k = json.loads((out / "agreement_pilot.json").read_text())

    L = ["# Pilot report", ""]
    est = rate(d, "lenient", "core"); lo, hi = boot(d, lambda x: rate(x, "lenient", "core"))
    verdict, why = decide(k["kappa"], est, lo, cfg)
    L += [f"**Decision: {verdict}.** {why}", "",
          f"- Labels judged wrong among feature, fix and documentation pull requests: {est:.1%} (95% interval {lo:.1%} to {hi:.1%}). Limit: {cfg['min_disagreement']:.0%}.",
          f"- Agreement between labellers: kappa {k['kappa']:.2f} ({k['kappa_low']:.2f} to {k['kappa_high']:.2f}). Limit: {cfg['min_kappa']:.2f}.",
          f"- Items: {len(d)} used, {n_unclear} unclear and left out.",
          f"- Labellers could tell the author group for {k['guessed_author']['A']:.0%} (A) and {k['guessed_author']['B']:.0%} (B) of items.", "",
          "A label counts as wrong only if neither the main nor a second defensible type matches it.", "",
          "## Error by slice", "", "| Slice | Items | Wrong | 95% interval | Wrong, main type only |", "|---|---|---|---|---|"]
    def line(name, x, col=None):
        if len(x) < 5: return f"| {name} | {len(x)} | too few | | |"
        l, h = boot(x, lambda z: rate(z, "lenient", col))
        return f"| {name} | {int(x[col].sum()) if col else len(x)} | {rate(x,'lenient',col):.1%} | {l:.1%} to {h:.1%} | {rate(x,'strict',col):.1%} |"
    L += [line("All types", d), line("Feature, fix, documentation", d, "core")]
    L += [line(f"Label from {n}", d[d["source"] == s]) for s, n in zip(SOURCES, ("a real prefix", "a bare first word", "GPT-4.1-mini"))]
    L += [line(g.capitalize() + " pull requests", d[d["group"] == g]) for g in ("agent", "human")]
    L += [f"\nWith build, CI and chore merged, {rate(d,'coarse'):.1%} of all labels are wrong.", "",
          "The pilot is too small to conclude that agents and humans differ.", "",
          "## Precision and recall by type", "", "| Type | AIDev items | Final items | Precision | Recall |", "|---|---|---|---|---|"]
    for t in cfg["core_types"] + ["refactor", "perf", "test"]:
        p, r = d["type"] == t, d["gold"] == t; both = d["w"][p & r].sum()
        f = lambda x: f"{both / x:.0%}" if x else "none"
        L.append(f"| {t} | {p.sum()} | {r.sum()} | {f(d['w'][p].sum())} | {f(d['w'][r].sum())} |")
    conf = d.pivot_table(index="type", columns="gold", values="w", aggfunc="sum", fill_value=0)
    conf.round(1).to_csv(out / "confusion_weighted.csv")
    d.drop(columns=["ok", "title", "body"]).to_csv(out / "pilot_scored.csv", index=False)
    (out / "pilot_report.md").write_text("\n".join(L) + "\n", encoding="utf-8"); print("\n".join(L))
