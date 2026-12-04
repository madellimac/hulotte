"""Draw the first test images with the class found by the hardware, from results/predictions.csv.

    ./build/digit_mlp && python tools/plot_digits.py [-o digits.svg]   (from the example directory)

Needs matplotlib (pip install matplotlib).
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

INK = "#0E4F56"
ACCENT = "#E8603C"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", nargs="?", type=Path, default=Path("results/predictions.csv"))
    parser.add_argument("-o", "--output", type=Path, default=Path("digits.svg"))
    parser.add_argument("--columns", type=int, default=12)
    args = parser.parse_args()

    with open(args.csv, newline="") as file:
        rows = list(csv.DictReader(file))
    rows_count = (len(rows) + args.columns - 1) // args.columns
    cmap = LinearSegmentedColormap.from_list("ink", ["white", INK])

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 9, "svg.fonttype": "none"})
    figure, axes = plt.subplots(rows_count, args.columns, figsize=(args.columns * 0.75, rows_count * 0.95), dpi=150)
    for axis in axes.flat:
        axis.set_axis_off()
    for axis, row in zip(axes.flat, rows):
        image = [[int(row[f"p{8 * r + c}"]) for c in range(8)] for r in range(8)]
        label, hardware = int(row["label"]), int(row["hardware"])
        wrong = hardware != label
        axis.set_axis_on()
        axis.imshow(image, cmap=cmap, vmin=0, vmax=16)
        axis.set_xticks([])
        axis.set_yticks([])
        for spine in axis.spines.values():
            spine.set_color(ACCENT if wrong else "#C9D6D4")
            spine.set_linewidth(2.2 if wrong else 0.8)
        axis.set_title(f"{label} → {hardware}" if wrong else str(hardware), color=ACCENT if wrong else INK,
                       fontweight="bold" if wrong else "normal", pad=2)
    figure.tight_layout(pad=0.3, h_pad=0.4, w_pad=0.2)
    figure.savefig(args.output, facecolor="white")
    print(f"Digits drawn in {args.output}")


if __name__ == "__main__":
    main()
