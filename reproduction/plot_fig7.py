#!/usr/bin/env python3
"""Replot Fig. 7 using published bar labels, without rerunning synthesis.

Source: Wei Zhou et al., Automating Database-Native Function Code Synthesis
with LLMs, arXiv:2604.06231v1, PDF page 17 (article page 141:17), Fig. 7.
https://arxiv.org/pdf/2604.06231v1
Paper license: CC BY 4.0. Numeric labels are transcribed as printed, rather
than inferred from pixel heights or recomputed from assumed sample counts.
"""
from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import sys
import tempfile

SOURCE_URL = "https://arxiv.org/pdf/2604.06231v1"
CAPTION = "Fig. 7. Overall Code Synthesis Accuracy (%) of Different Synthesis Methods."

# Order matches both the paper's bars and its column-major, two-row legend.
METHODS = (
    "Qwen3-Coder-Plus", "GPT-5", "Claude Opus 4.1", "Claude Sonnet 4.5",
    "Qwen3-Coder-Plus (+ CodeRAG)", "GPT-5 (+ CodeRAG)",
    "Claude Opus 4.1 (+ CodeRAG)", "Claude Sonnet 4.5 (+ CodeRAG)",
    "Qwen Code", "Claude Code", "TRAE", "DBCooker",
)

# Each row contains the 12 published labels in METHODS order. Keep decimal
# precision as printed (e.g. 28.0, 46.9, 19.18), including unusual values.
PANELS = (
    ("SQLite", "Acc_EXE", (18.67, 24.0, 28.0, 28.0, 20.0, 36.0, 52.0, 32.0, 60.0, 76.0, 78.67, 89.33)),
    ("SQLite", "Acc_RES", (16.0, 20.0, 22.67, 20.0, 17.33, 32.0, 48.0, 24.0, 44.0, 57.33, 52.0, 76.0)),
    ("PostgreSQL", "Acc_EXE", (17.24, 6.21, 11.72, 14.48, 25.52, 21.38, 46.9, 20.0, 43.45, 45.52, 50.0, 78.62)),
    ("PostgreSQL", "Acc_RES", (6.21, 3.45, 8.97, 12.41, 15.17, 13.1, 36.55, 15.17, 30.34, 35.17, 19.18, 58.62)),
    ("DuckDB", "Acc_EXE", (32.81, 42.19, 23.44, 31.25, 42.97, 42.19, 41.41, 37.5, 4.69, 48.44, 57.81, 68.75)),
    ("DuckDB", "Acc_RES", (28.91, 37.5, 20.31, 31.25, 36.72, 37.5, 36.72, 31.25, 3.91, 39.84, 39.84, 60.94)),
)
COLORS = (
    "#45549A", "#ABD0FF", "#F3CF53", "#272727",
    "#45549A", "#ABD0FF", "#F3CF53", "#272727",
    "#283F89", "#ABD0FF", "#F3CF53", "#AA4C83",
)
HATCHES = ("", "/////", "-----", "|||||", "/////", "+++++", "xxxxx", "+++++", ".....", "xxxxx", "/////", "-----")
LIMITS = ((103, 20), (87, 20), (90, 20), (67, 10), (78, 20), (70, 20))


def prepare_output(path: Path) -> Path:
    path = path.absolute()
    if path.exists() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Use a new output directory without symlink path components")
    if ".git" in path.parts:
        raise ValueError("Output cannot be inside Git metadata")
    cases = Path(__file__).resolve().parent / "cases"
    resolved = path.resolve()
    if resolved == cases or cases in resolved.parents:
        raise ValueError("Output cannot be inside reproduction cases")
    return resolved


def render(output: Path, dpi: int) -> None:
    # Cache stays in an automatically cleaned temporary directory. No changes
    # to the user's Matplotlib configuration or project dependency files.
    with tempfile.TemporaryDirectory(prefix="opencook-fig7-mpl-") as cache:
        os.environ["MPLCONFIGDIR"] = cache
        os.environ.setdefault("XDG_CACHE_HOME", cache)
        try:
            import matplotlib
        except ModuleNotFoundError as exc:
            if exc.name != "matplotlib":
                raise
            raise ValueError("Matplotlib is required: python -m pip install matplotlib") from exc
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        if any(len(values) != len(METHODS) or any(not 0 <= v <= 100 for v in values)
               for _, _, values in PANELS):
            raise ValueError("Expected 12 percentages per panel, each between 0 and 100")
        with plt.rc_context({
            "font.family": "DejaVu Serif", "font.size": 9,
            "axes.labelweight": "bold", "axes.linewidth": 0.7,
            "hatch.linewidth": 0.65, "pdf.fonttype": 42,
            "svg.fonttype": "none", "axes.unicode_minus": False,
        }):
            fig, axes = plt.subplots(1, 6, figsize=(17.0, 3.7))
            fig.subplots_adjust(left=0.038, right=0.995, top=0.735, bottom=0.245, wspace=0.27)
            legend_handles = []
            for panel_index, (ax, (_, metric, values), (limit, interval)) in enumerate(zip(axes, PANELS, LIMITS)):
                ax.set_facecolor("#F9FAFB")
                ax.set_axisbelow(True)
                ax.grid(axis="y", color="#DDDDDD", linewidth=0.5)
                for index, (value, color, hatch) in enumerate(zip(values, COLORS, HATCHES)):
                    bar = ax.bar(index, value, width=0.80, color=color, hatch=hatch,
                                 edgecolor="white", linewidth=0.6, zorder=3)
                    if panel_index == 0:
                        legend_handles.append(bar[0])
                    ax.annotate(str(value), (index, value), xytext=(0, 2.0),
                                textcoords="offset points", ha="center", va="bottom",
                                fontsize=5.7, fontweight="bold")
                ax.set_xlim(-0.65, len(METHODS) - 0.35)
                ax.set_ylim(0, limit)
                ax.set_yticks(list(range(0, limit + 1, interval)))
                ax.set_xticks([])
                ax.tick_params(axis="y", direction="in", length=2.5, labelsize=7.5)
                suffix = metric.split("_")[1]
                ax.set_ylabel(r"$\mathbf{Acc}_{\mathbf{" + suffix + "}}$", fontsize=10, labelpad=2)
            legend = fig.legend(legend_handles, METHODS, ncol=6, loc="upper center",
                                bbox_to_anchor=(0.515, 0.975), fontsize=8.5,
                                handlelength=2.0, handletextpad=0.65, columnspacing=1.45,
                                borderpad=0.5, labelspacing=0.45, frameon=True)
            legend.get_frame().set_linewidth(0.5)
            for text in legend.get_texts():
                text.set_fontweight("bold")
            # Preserve horizontal labels while separating adjacent near-equal
            # values that overlap in the published figure.
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            for ax in axes:
                placed = []
                for label in ax.texts:
                    for _ in range(12):
                        label.update_positions(renderer)
                        box = label.get_window_extent(renderer).expanded(1.03, 1.08)
                        if not any(box.overlaps(previous) for previous in placed):
                            break
                        label.set_position((0, label.get_position()[1] + 6.0))
                    placed.append(label.get_window_extent(renderer))
            for index, name in enumerate(("SQLite", "PostgreSQL", "DuckDB")):
                first = axes[2 * index].get_position()
                second = axes[2 * index + 1].get_position()
                fig.text((first.x0 + second.x1) / 2, 0.17, f"({chr(97 + index)}) {name}",
                         ha="center", va="center", fontsize=12, fontweight="bold")
            fig.text(0.5, 0.055, CAPTION, ha="center", va="center", fontsize=11)
            output.mkdir(parents=True, exist_ok=False)
            for extension in ("pdf", "svg", "png"):
                metadata = {"Title": CAPTION, "Creator": "OpenCook Fig. 7 reproduction", "Description": SOURCE_URL}
                if extension == "pdf":
                    metadata = {"Title": CAPTION, "Author": "Wei Zhou et al. (source data)",
                                "Subject": f"Replot of published Fig. 7 labels; {SOURCE_URL}",
                                "Creator": "OpenCook Fig. 7 reproduction"}
                fig.savefig(output / f"fig7_overall_accuracy.{extension}", dpi=dpi,
                            facecolor="white", metadata=metadata)
            plt.close(fig)
        with (output / "fig7_data.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("method", *(f"{db}_{metric}" for db, metric, _ in PANELS)))
            for index, method in enumerate(METHODS):
                writer.writerow((method, *(values[index] for _, _, values in PANELS)))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "outputs/fig7",
                        help="New output directory; existing files are never overwritten")
    parser.add_argument("--dpi", type=int, default=300, help="PNG resolution (default: 300)")
    args = parser.parse_args(argv)
    try:
        if args.dpi <= 0:
            raise ValueError("DPI must be positive")
        output = prepare_output(args.output)
        render(output, args.dpi)
        print(f"Fig. 7 reproduced from 72 published percentages: {output}")
        return 0
    except (ValueError, OSError, ImportError) as exc:
        print(f"Plot failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
