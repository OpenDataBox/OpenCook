# OpenCook: reproduction without an API key

English | [简体中文](README_ZH.md)

The default **mock mode** demonstrates source removal and restoration for SQLite `abs`
and `sum`. Replies and database validation are mocked; source edits are real.
A Fig. 7 plotting script and optional real experiments are also available.

## 1. Prepare the environment

These commands target Linux. Use Python 3.10+ and run from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Mock needs no additional dependencies, API key, database service or complete database source.**
The required `func.c` is bundled. All output directories must be new; choose another name when rerunning.

## 2. Mock: one task or all examples

```bash
# One task; sqlite-sum is also available
python -I -S reproduction/run.py --mode mock --case sqlite-abs --play --delay 0.5 --output reproduction/outputs/mock-abs

# Both bundled examples
python -I -S reproduction/run.py --mode mock --case all --play --delay 0.5 --output reproduction/outputs/mock-all
```

`--play` shows replies, tool results and actual edit diffs. Replace `--play --delay 0.5`
with `--step` to advance with Enter. Omit playback options for plain logs.
Ctrl+C stops execution and preserves completed edits and reports.

For one task, open `reproduction/outputs/mock-abs/report.html`. For a batch, open
`reproduction/outputs/mock-all/<case>/report.html`; the summary is `mock-all/summary.json`.
Each case contains source snapshots in `original/`, `initial/` and `source/`, removal
and restoration patches, a trajectory and result JSON. Mock success requires source
hashes to match; actual build and SQL execution are skipped.

## 3. Replot paper Fig. 7

```bash
python -m pip install matplotlib
python reproduction/plot_fig7.py --output reproduction/outputs/fig7
```

Plots the paper’s Fig. 7 data and exports PDF, SVG, PNG and CSV.

## 4. Optional: real experiments

Real mode requires Bubblewrap (`bwrap`) on Linux, full OpenCook dependencies,
database build dependencies and your own model configuration:

```bash
python -m pip install -e .
```

Create a local `opencook_config.yaml` using `opencook_config.example.yaml`; reuse an existing configuration.
Use `reproduction/experiment.example.json` to create `reproduction/experiment.local.json`, and set:

- `agent_config`: model and Agent configuration file.
- `databases.<db>.repository`: complete database source Git repository root.
- `databases.<db>.revision`: source commit, already pinned in the example to match the task dataset.
- `databases.<db>.build` and `test`: build and function test argument lists; `{function_name}` selects the target.

Database source repositories and pinned revisions (also set in the example configuration):

| Database | Source repository | Pinned revision |
| --- | --- | --- |
| SQLite | [sqlite/sqlite](https://github.com/sqlite/sqlite) | [8ed5e7365e6f12f427910188bbf6b254daad2ef6](https://github.com/sqlite/sqlite/commit/8ed5e7365e6f12f427910188bbf6b254daad2ef6) |
| PostgreSQL | [postgres/postgres](https://github.com/postgres/postgres) | [5b40ce749c6fed49772458fca0fda633ae390b08](https://github.com/postgres/postgres/commit/5b40ce749c6fed49772458fca0fda633ae390b08) |
| DuckDB | [duckdb/duckdb](https://github.com/duckdb/duckdb) | [71c5c07cdd295e9409c0505885033ae9eb6b5ddd](https://github.com/duckdb/duckdb/commit/71c5c07cdd295e9409c0505885033ae9eb6b5ddd) |

`benchmark/tasks.jsonl` contains SQLite 75, PostgreSQL 145 and DuckDB 128 tasks (348 total).
Its source fields are implementation and dependency excerpts; paths are relative to the corresponding
repository. Real mode identifies implementations and removes exact matches automatically.
A version mismatch or ambiguous location stops execution.

```bash
# Run one real task
python reproduction/run.py --mode real --experiment-config reproduction/experiment.local.json --task sqlite:abs --output reproduction/outputs/real-abs

# Run all 348 real tasks
python reproduction/run.py --mode real --experiment-config reproduction/experiment.local.json --task all --output reproduction/outputs/real-all
```

Optional preflight: add `--check` to either real command to inspect configuration and
source locations without starting the experiment.
Each task starts with a new source copy from its database's pinned commit and a new Agent process;
source edits and build files from previous tasks are not reused. The original repository stays unchanged.
Success requires generation, an actual build and the configured function tests to pass; timeouts fail.
Outputs are `<output>/summary.json` and `<output>/<database-function>/`, containing source,
implementation patches, results, model trajectories and logs.

[License](LICENSE). Database source excerpts retain their respective licenses; SQLite source is public domain.
Paper attribution and license are recorded in the plotting script header.
