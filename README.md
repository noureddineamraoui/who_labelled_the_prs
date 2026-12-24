# Who labelled the pull requests?

Pilot for a study of errors in the AI-generated task types of the AIDev dataset, and of what those errors do to published comparisons of AI coding agents.

## Why the labels need checking

AIDev's published code (`analysis/classify_pr.py`) labels a pull request in two steps:

1. **A title rule.** If the title starts with a type word such as `fix` or `build`, that word becomes the label.
2. **GPT-4.1-mini**, for all other titles, from the title and description.

The rule does not require the colon of a real prefix (`build: ...`). A title such as "Build user dashboard" is therefore labelled `build`, and the model never sees it. `01_sample.py` measures how often this happens.

## Run it

1. Push this folder to GitHub.
2. Create a GitHub token with no permissions selected (enough for public data) and save it in Colab under Secrets as `GITHUB_TOKEN`.
3. Open `notebooks/pilot.ipynb` in Colab, set `REPO_URL`, and run the cells in order.

| Step | Script | Result |
|---|---|---|
| Download | `00_download.py` | Five AIDev v3 tables |
| Sample | `01_sample.py` | Label sources by group, and the frozen sample in `splits/` |
| Code changes | `02_fetch_diffs.py` | Changed files, from GitHub, for agents and humans alike |
| Labelling pages | `03_build_labeller.py` | One offline page per person |
| Agreement | `04_agreement.py` | Cohen's kappa, and a page with the disagreements |
| Decision | `05_report.py` | `outputs/pilot_report.md` |

## Design

- **300 pull requests:** 2 groups (agent, human) x 3 label sources (real prefix, bare first word, GPT-4.1-mini) x 50. Results are weighted back to the size of each cell.
- **24 practice items** (4 per cell), never used in results.
- **Repositories above 500 stars only,** because AIDev's human pull requests come only from those.
- **AIDev v3,** because later releases do not include the task types.
- **Hidden from labellers:** group, author, agent names, AIDev's label, and any type prefix in the title.

## Stop rule, set before labelling

Applied to pull requests that are feature, fix or documentation in AIDev or in the final labels.

| Result | Decision |
|---|---|
| Kappa below 0.60 | Redefine the types |
| At most 5% wrong | Stop |
| Above 5%, and the whole 95% interval is above 5% | Continue |
| Above 5%, but the interval includes 5% | Label more: set `pilot_per_stratum` to 80, then rerun from `02`. Existing answers stay valid; load each saved CSV in the new page. |

The pilot is too small to show that agents and humans differ. That needs the full study.

## Tests

`python -m pytest -q tests` runs the whole pipeline on made-up data. The code has not yet been run on the real AIDev files. `01_sample.py` prints checks that should be read on the first run: matched rows, and how often the title rule reproduces the released labels.

Data: AIDev, CC BY 4.0, https://huggingface.co/datasets/hao-li/AIDev
