"""Exercise 3: turn results/codec_wars.csv into a table and a chart.

Writes results/codec_wars.md (the table) and results/codec_wars.png (VMAF against
encoding time; the area of each point is the file size).
Needs matplotlib, which the API does not use: pip install matplotlib
"""
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parent.parent / "results"
NAMES = {"vp8": "VP8", "vp9": "VP9", "h265": "H.265", "av1": "AV1"}
POINT, TEXT, MUTED, GRID = "#257de0", "#191919", "#666666", "#e4e4e4"
AREA_PER_MB = 160  # points^2


def markdown_table(rows):
    lines = ["| Codec | Encoder | Preset | Passes | Bitrate | Time | Size | VMAF |",
             "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        spread = f" ± {float(row['stdev_seconds']):.2f}" if row["stdev_seconds"] else ""
        lines.append(
            f"| {NAMES[row['codec']]} | `{row['encoder']}` | `{row['preset']}` | {row['passes']} "
            f"| {row['real_kbps']} kb/s | {float(row['mean_seconds']):.2f}{spread} s "
            f"| {int(row['size_bytes']) / 1e6:.2f} MB | {float(row['vmaf_mean']):.2f} |")
    return "\n".join(lines) + "\n"


def draw_chart(rows, report, path):
    settings = report["settings"]
    times = [float(row["mean_seconds"]) for row in rows]
    scores = [float(row["vmaf_mean"]) for row in rows]
    sizes = [int(row["size_bytes"]) / 1e6 for row in rows]

    plt.rcParams.update({"font.family": "sans-serif", "text.color": TEXT})
    figure, axis = plt.subplots(figsize=(9, 5.4))
    axis.scatter(times, scores, s=[size * AREA_PER_MB for size in sizes], color=POINT,
                 edgecolor="white", linewidth=1.5, zorder=3)
    for row, x, y, size in zip(rows, times, scores, sizes):
        axis.annotate(f"{NAMES[row['codec']]}  ({size:.2f} MB)", (x, y), xytext=(17, 0),
                      textcoords="offset points", va="center", fontsize=11)

    axis.set_xlim(0, max(times) * 1.25)
    margin = max(1, (max(scores) - min(scores)) * 0.2)
    axis.set_ylim(min(scores) - margin, min(100, max(scores) + margin))
    axis.set_xlabel(f"Encoding time (s), mean of {settings['runs']} runs", color=MUTED)
    axis.set_ylabel("Quality (mean VMAF)", color=MUTED)
    axis.set_title("Codec Wars: quality against encoding time", loc="left", fontsize=13,
                   fontweight="bold", pad=26)
    axis.text(0, 1.03, "The area of each point is the file size. The VMAF axis does not start "
              "at 0.", transform=axis.transAxes, color=MUTED, fontsize=9.5)
    axis.grid(color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(length=0, labelcolor=MUTED)
    axis.spines[:].set_visible(False)
    figure.text(0.01, 0.015, f"Big Buck Bunny, first {settings['seconds']:g} s, "
                f"{settings['width']}x{settings['height']}, target {settings['target_kbps']} kb/s. "
                f"{report['environment']['cpu']}, FFmpeg {report['environment']['ffmpeg']}",
                fontsize=8.5, color=MUTED)
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    figure.savefig(path, dpi=150)


def main():
    with open(RESULTS / "codec_wars.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    # Settings and computer are only in the JSON; here they are just for the caption
    report = json.loads((RESULTS / "codec_wars.json").read_text())
    table = markdown_table(rows)
    (RESULTS / "codec_wars.md").write_text(table, encoding="utf-8")
    draw_chart(rows, report, RESULTS / "codec_wars.png")
    print(table)


if __name__ == "__main__":
    main()
