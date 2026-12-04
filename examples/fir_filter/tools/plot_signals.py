"""Plot the noisy input and the output of the hardware filter, from results/fir_signals.csv.

    ./build/fir_filter && python tools/plot_signals.py [-o signals.svg]   (from the example directory)

Needs matplotlib (pip install matplotlib).
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK = "#0E4F56"
ACCENT = "#E8603C"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", nargs="?", type=Path, default=Path("results/fir_signals.csv"))
    parser.add_argument("-o", "--output", type=Path, default=Path("signals.svg"))
    parser.add_argument("--samples", type=int, default=400)
    args = parser.parse_args()

    with open(args.csv, newline="") as file:
        rows = list(csv.DictReader(file))[: args.samples]
    n = [int(row["n"]) for row in rows]
    noisy = [int(row["noisy"]) for row in rows]
    filtered = [int(row["filtered"]) for row in rows]

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "svg.fonttype": "none"})
    figure, axes = plt.subplots(figsize=(8, 3.2), dpi=150)
    axes.plot(n, noisy, color=INK, alpha=0.35, linewidth=0.9, label="input: noisy sine")
    axes.plot(n, filtered, color=ACCENT, linewidth=2.0, label="output of the Verilator block")
    axes.set_xlabel("sample")
    axes.set_ylabel("value (16-bit)")
    axes.set_xlim(n[0], n[-1])
    axes.grid(color="#D5DEDC", linewidth=0.6)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    axes.legend(loc="upper right", frameon=False, ncols=2)
    figure.tight_layout()
    figure.savefig(args.output, transparent=False, facecolor="white")
    print(f"Signals plotted in {args.output}")


if __name__ == "__main__":
    main()
