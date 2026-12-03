# OpenCook: reproduction without an API key

English | [简体中文](README_ZH.md)

This branch provides SQLite `abs` and `sum` edit replays and a paper Fig. 7 plot.
Replies are manually scripted; file edits are real. The full Agent loop,
compilation and SQL tests are not executed.

## 1. Prepare the environment

Use Python 3.10+ and run these commands from this branch's repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install matplotlib
```

Matplotlib is only needed for plotting; skip installation for edit replay alone.
On Windows, create the environment with `python`, then activate it with
`.venv\Scripts\Activate.ps1`. No API key, database server or full OpenCook
installation is needed.

## 2. Run reproduction

```bash
# Replay edits for both functions
python -I -S reproduction/run.py --case all --play --delay 0.5 --output reproduction/outputs/run-1

# Replot paper Fig. 7
python reproduction/plot_fig7.py --output reproduction/outputs/fig7-run-1
```

Output directories must not exist. Choose new names for subsequent runs;
case inputs and existing files are preserved. For one edit case, replace `all`
with `sqlite-abs` or `sqlite-sum`.
`--play` shows replies, tool results and actual edit diffs; `--delay` sets seconds
between turns. Replace `--play --delay 0.5` with `--step` to advance with Enter.
Omit playback options for plain logs. Ctrl+C stops subsequent steps and saves
partial edits and reports. Step mode requires interactive terminal input.

Fig. 7 uses 72 percentages transcribed from the bar labels on
[PDF page 17](https://arxiv.org/pdf/2604.06231v1). It replots published data without
rerunning accuracy experiments. Both workflows run offline after dependencies
are installed.

## 3. Inspect results

| Output location | Contents |
|---|---|
| `reproduction/outputs/run-1/summary.json` | Summary of both edit cases |
| `reproduction/outputs/run-1/<case>/` | Edited source, patch, trajectory, result JSON and `report.html` |
| `reproduction/outputs/fig7-run-1/` | Fig. 7 in PDF, SVG and PNG, plus data CSV |

Editing success means the final source hash matches the reference; build and
SQL validation remain `skipped`. Plot artifacts are generated only in `outputs/`
and are not bundled. Two edit examples remain for preview:
[abs](reproduction/examples/sqlite-abs/report.html),
[sum](reproduction/examples/sqlite-sum/report.html).
Git ignores `outputs/` and `.venv/`.

Optional runner checks:

```bash
python -I -S -B -m unittest discover -s reproduction/tests -v
```

[License](LICENSE). SQLite source is public domain; paper attribution and license
are recorded in the plotting script header.
