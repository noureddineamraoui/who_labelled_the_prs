"""Describe where AIDev's labels come from, then draw the frozen pilot sample."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from labelaudit.common import (REPO, RULE_REASON, SOURCES, dirs, label_source, load_config,
                               parser, rule_label)


def read(data, name):
    return pd.read_parquet(data / "aidev_v3" / f"{name}.parquet")


def attach_type(pr, tt):
    key = "pr_id" if "pr_id" in tt.columns else "id"
    cols = [key, "type"] + (["reason"] if "reason" in tt.columns else [])
    tt = tt[cols].rename(columns={key: "id"})
    tt["id"] = tt["id"].astype("int64")
    if tt["id"].duplicated().any():
        print(f"  note: {tt['id'].duplicated().sum()} repeated ids in the type table; first kept")
        tt = tt.drop_duplicates("id")
    pr = pr.copy(); pr["id"] = pr["id"].astype("int64")
    out = pr.drop_duplicates("id").merge(tt, on="id", how="inner", validate="one_to_one")
    print(f"  {len(pr):,} pull requests, {len(out):,} with a type")
    return out


def population(data, cfg):
    repo = read(data, "repository")[["url", "stars"]].drop_duplicates("url")
    print("agents:"); ag = attach_type(read(data, "pull_request"), read(data, "pr_task_type"))
    print("humans:"); hu = attach_type(read(data, "human_pull_request"), read(data, "human_pr_task_type"))
    ag["group"], hu["group"] = "agent", "human"
    if "agent" not in hu.columns:
        hu["agent"] = "Human"
    # Human pull requests come only from repositories above 500 stars, so agents
    # are restricted to the same repository sizes. Otherwise groups are not comparable.
    ag = ag.merge(repo, left_on="repo_url", right_on="url", how="left")
    lost = ag["stars"].isna().mean()
    print(f"  agents without a star count: {lost:.1%} (dropped)")
    if lost > 0.10:
        raise SystemExit("Too many repositories without a match. Compare repo_url in pull_request with url in repository.")
    ag = ag[ag["stars"] > cfg["min_stars"]]
    print(f"  agents in repositories above {cfg['min_stars']} stars: {len(ag):,}")
    keep = ["id", "number", "title", "body", "agent", "group", "repo_url", "html_url",
            "created_at", "merged_at", "state", "type", "reason"]
    df = pd.concat([ag, hu], ignore_index=True)
    df = df[[c for c in keep if c in df.columns]]
    df["type"] = df["type"].astype(str).str.lower().str.strip()
    df["source"] = df["title"].map(label_source)
    return df


def check_rule(df):
    """The published rule must reproduce the released labels, or the strata mean nothing."""
    r = df["title"].map(rule_label)
    m = r.notna()
    print(f"\nTitle rule applies to {m.mean():.1%} of pull requests; "
          f"released label equals the rule's label for {(r[m] == df.loc[m, 'type']).mean():.1%} of them.")
    if "reason" in df.columns and df["reason"].notna().any():
        said = df["reason"].astype(str).str.contains(RULE_REASON, case=False, regex=False)
        print(f"The 'reason' column names the title rule for {said.mean():.1%}; "
              f"both agree on {(said == m).mean():.1%} of pull requests.")
        print(pd.crosstab([df["group"], df["source"]], said.rename("reason_names_title_rule")).to_string())


def draw(df, cfg):
    rng = np.random.default_rng(cfg["seed"])
    nc, np_, nr = cfg["calibration_per_stratum"], cfg["pilot_per_stratum"], cfg["reserve_per_stratum"]
    parts = []
    for g in ("agent", "human"):
        for s in SOURCES:
            pool = df[(df["group"] == g) & (df["source"] == s)].sort_values("id")
            take = pool.iloc[rng.permutation(len(pool))[: nc + np_ + nr]].copy()
            take["stratum"], take["order"], take["N_stratum"] = f"{g}/{s}", range(len(take)), len(pool)
            take["part"] = ["calibration" if i < nc else "pilot_queue" for i in range(len(take))]
            if len(pool) < nc + np_:
                print(f"  warning: {g}/{s} holds only {len(pool)} pull requests")
            parts.append(take)
    return pd.concat(parts, ignore_index=True)


if __name__ == "__main__":
    p = parser(__doc__); p.add_argument("--force", action="store_true", help="redraw a frozen sample")
    a = p.parse_args(); cfg = load_config(); data, out = dirs(a.root)
    df = population(data, cfg)
    check_rule(df)
    tab = (df.groupby(["group", "source"]).size().unstack(fill_value=0).reindex(columns=SOURCES, fill_value=0))
    print("\nWhere the labels come from (row %):")
    print((100 * tab.div(tab.sum(axis=1), axis=0)).round(1).to_string()); print(tab.to_string())
    tab.to_csv(out / "label_source_by_group.csv")
    (df.groupby(["group", "source", "type"]).size().rename("n").reset_index()
       .to_csv(out / "label_source_by_type.csv", index=False))
    frozen = REPO / "splits" / "pilot_sample.csv"
    drive = data / "pilot_sample.csv"
    if (frozen.exists() or drive.exists()) and not a.force:
        src = frozen if frozen.exists() else drive
        print(f"\nSample already frozen: {src}. Nothing redrawn (use --force before labelling starts only).")
        s = pd.read_csv(src)
    else:
        s = draw(df, cfg)[["id", "number", "repo_url", "group", "source", "stratum", "part", "order", "N_stratum"]]
    s.to_csv(frozen, index=False); s.to_csv(drive, index=False)
    df[df["id"].isin(s["id"])].to_parquet(data / "pilot_population.parquet")
    print("\n" + s.groupby(["stratum", "part"]).size().unstack(fill_value=0).to_string())
    print(f"\nCommit {frozen.relative_to(REPO)} to GitHub now: it fixes the sample before anyone labels.")
