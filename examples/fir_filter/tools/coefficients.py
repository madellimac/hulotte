"""Coefficients of the FIR filter: 15-tap low-pass, Hamming window, quantized to Q15.

The example does not need it: the coefficients are in the code. Run it to print the coefficients pasted into src/hw/Fir_filter.sv and src/custom/Fir_reference.cpp.
Only the Python standard library is needed.
"""

import math

N_TAPS = 15
CUTOFF = 0.05      # normalized to the sampling frequency
SCALE = 1 << 15    # Q15


def low_pass(n_taps: int, cutoff: float) -> list[float]:
    middle = (n_taps - 1) / 2
    taps = []
    for k in range(n_taps):
        t = k - middle
        ideal = 2 * cutoff if t == 0 else math.sin(2 * math.pi * cutoff * t) / (math.pi * t)
        window = 0.54 - 0.46 * math.cos(2 * math.pi * k / (n_taps - 1))
        taps.append(ideal * window)
    gain = sum(taps)
    return [tap / gain for tap in taps]         # unit gain at DC


def quantize(taps: list[float]) -> list[int]:
    coefficients = [round(tap * SCALE) for tap in taps]
    coefficients[len(coefficients) // 2] += SCALE - sum(coefficients)    # keep the DC gain exactly 1
    return coefficients


if __name__ == "__main__":
    coefficients = quantize(low_pass(N_TAPS, CUTOFF))
    print(", ".join(str(c) for c in coefficients))
    print(f"sum = {sum(coefficients)} (Q15 unit gain = {SCALE})")
