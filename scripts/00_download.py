"""Download the five AIDev v3 tables that the pilot needs (about 25 MB)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from huggingface_hub import hf_hub_download
from labelaudit.common import dirs, load_config, parser

TABLES = ["pull_request", "human_pull_request", "pr_task_type", "human_pr_task_type", "repository"]

if __name__ == "__main__":
    a = parser(__doc__).parse_args(); cfg = load_config(); data, _ = dirs(a.root)
    for t in TABLES:
        hf_hub_download(cfg["hf_repo"], f"{t}.parquet", repo_type="dataset",
                        revision=cfg["hf_revision"], local_dir=data / "aidev_v3")
        print("ok", t)
