"""Train the 64-16-10 perceptron of the example on the 8x8 digits of scikit-learn, then quantize it.

    pip install numpy scikit-learn
    python tools/train.py

The example does not need it: its outputs are committed. Writes, from the same trained network, so that they
cannot drift apart:
  - src/custom/Digit_images.hpp    the test images (pixels from 0 to 16) and their labels;
  - src/custom/Mlp_weights.hpp     float and int8 weights, for Mlp_float and Mlp_reference;
  - src/hw/Mlp_hw.sv               int8 weights, between the WEIGHTS markers.

Integer inference (Mlp_reference and Mlp_hw do exactly this):
  acc1[n]  = b1q[n] + sum_p w1q[n][p] * x[p]          x from 0 to 16, w1q int8
  h[n]     = clamp(acc1[n] >> HIDDEN_SHIFT, 0, 127)    ReLU and requantization
  score[m] = b2q[m] + sum_n w2q[m][n] * h[n]           w2q int8
  class    = first index of the highest score
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split

N_IN, N_HIDDEN, N_OUT = 64, 16, 10
HERE = Path(__file__).resolve().parents[1]     # the example directory


def train(x: np.ndarray, y: np.ndarray, epochs: int = 1500, rate: float = 0.01, seed: int = 0):
    """Full-batch Adam on the cross-entropy; x is scaled to [0, 1]."""
    rng = np.random.default_rng(seed)
    params = [rng.normal(0, math.sqrt(2 / N_IN), (N_HIDDEN, N_IN)), np.zeros(N_HIDDEN),
              rng.normal(0, math.sqrt(2 / N_HIDDEN), (N_OUT, N_HIDDEN)), np.zeros(N_OUT)]
    moments = [[np.zeros_like(p), np.zeros_like(p)] for p in params]
    targets = np.eye(N_OUT)[y]
    for step in range(1, epochs + 1):
        w1, b1, w2, b2 = params
        hidden = np.maximum(x @ w1.T + b1, 0)
        scores = hidden @ w2.T + b2
        probabilities = np.exp(scores - scores.max(axis=1, keepdims=True))
        probabilities /= probabilities.sum(axis=1, keepdims=True)
        d_scores = (probabilities - targets) / len(x)
        d_hidden = (d_scores @ w2) * (hidden > 0)
        grads = [d_hidden.T @ x + 1e-4 * w1, d_hidden.sum(axis=0), d_scores.T @ hidden + 1e-4 * w2, d_scores.sum(axis=0)]
        for param, grad, moment in zip(params, grads, moments):
            moment[0] = 0.9 * moment[0] + 0.1 * grad
            moment[1] = 0.999 * moment[1] + 0.001 * grad ** 2
            param -= rate * (moment[0] / (1 - 0.9 ** step)) / (np.sqrt(moment[1] / (1 - 0.999 ** step)) + 1e-8)
    return params


def predict_float(params, x16: np.ndarray) -> np.ndarray:
    w1, b1, w2, b2 = params
    hidden = np.maximum((x16 / 16.0) @ w1.T + b1, 0)
    return np.argmax(hidden @ w2.T + b2, axis=1)


def quantize(params, x16_train: np.ndarray) -> dict:
    w1, b1, w2, b2 = params
    scale_w1 = np.abs(w1).max() / 127
    w1q = np.clip(np.round(w1 / scale_w1), -127, 127).astype(np.int64)
    b1q = np.round(b1 / (scale_w1 / 16)).astype(np.int64)          # acc1 is in units of scale_w1 / 16
    acc1 = x16_train @ w1q.T + b1q
    shift = max(0, math.ceil(math.log2(np.percentile(acc1[acc1 > 0], 99.9) / 127)))
    scale_h = scale_w1 / 16 * 2 ** shift
    scale_w2 = np.abs(w2).max() / 127
    w2q = np.clip(np.round(w2 / scale_w2), -127, 127).astype(np.int64)
    b2q = np.round(b2 / (scale_w2 * scale_h)).astype(np.int64)
    return {"w1": w1q, "b1": b1q, "w2": w2q, "b2": b2q, "shift": shift}


def predict_int(q: dict, x16: np.ndarray) -> np.ndarray:
    acc1 = x16.astype(np.int64) @ q["w1"].T + q["b1"]
    hidden = np.clip(acc1 >> q["shift"], 0, 127)
    return np.argmax(hidden @ q["w2"].T + q["b2"], axis=1)    # argmax keeps the first maximum


def c_array(values, per_line: int = 16, fmt=str) -> str:
    values = [fmt(v) for v in np.ravel(values)]
    lines = [", ".join(values[i:i + per_line]) for i in range(0, len(values), per_line)]
    return "    " + ",\n    ".join(lines)


def write_cpp(params, q: dict, path: Path) -> None:
    w1, b1, w2, b2 = params
    real = lambda v: f"{v:.8g}f"
    path.write_text(f"""#pragma once
// Written by tools/train.py: do not edit. Weights of the 64-16-10 perceptron, float and int8.
// w1[n * n_in + p] weighs pixel p for hidden neuron n; w2[m * n_hidden + n] weighs hidden n for class m.

#include <array>
#include <cstdint>

namespace mlp {{

constexpr int n_in = {N_IN};
constexpr int n_hidden = {N_HIDDEN};
constexpr int n_out = {N_OUT};

// Float network (inputs scaled to [0, 1]).
constexpr std::array<float, {N_HIDDEN * N_IN}> w1_float = {{
{c_array(w1, 8, real)}}};
constexpr std::array<float, {N_HIDDEN}> b1_float = {{
{c_array(b1, 8, real)}}};
constexpr std::array<float, {N_OUT * N_HIDDEN}> w2_float = {{
{c_array(w2, 8, real)}}};
constexpr std::array<float, {N_OUT}> b2_float = {{
{c_array(b2, 8, real)}}};

// Integer network (inputs from 0 to 16), the one of src/hw/Mlp_hw.sv.
constexpr int hidden_shift = {q["shift"]};
constexpr std::array<std::int8_t, {N_HIDDEN * N_IN}> w1 = {{
{c_array(q["w1"])}}};
constexpr std::array<std::int32_t, {N_HIDDEN}> b1 = {{
{c_array(q["b1"], 8)}}};
constexpr std::array<std::int8_t, {N_OUT * N_HIDDEN}> w2 = {{
{c_array(q["w2"])}}};
constexpr std::array<std::int32_t, {N_OUT}> b2 = {{
{c_array(q["b2"], 8)}}};

}}
""", encoding="utf-8")


def write_images(images: np.ndarray, labels: np.ndarray, path: Path) -> None:
    rows = ",\n".join("    {" + ", ".join(str(int(v)) for v in image) + "}" for image in images)
    path.write_text(f"""#pragma once
// Written by tools/train.py: do not edit. The test images of the 8x8 digits of scikit-learn (20 %,
// random_state=0), from "Optical Recognition of Handwritten Digits", E. Alpaydin and C. Kaynak, UCI Machine
// Learning Repository, 1998, https://doi.org/10.24432/C50P49, CC BY 4.0.

#include <array>
#include <cstdint>

namespace digits {{

constexpr int n_images = {len(labels)};
constexpr int n_pixels = {N_IN};

// Pixels from 0 (white) to 16 (black), row by row.
constexpr std::array<std::array<std::uint8_t, n_pixels>, n_images> images = {{{{
{rows}
}}}};

constexpr std::array<std::uint8_t, n_images> labels = {{
{c_array(labels, 30)}}};

}}
""", encoding="utf-8")


def sv_literal(value: int, width: int) -> str:
    return f"-{width}'sd{-value}" if value < 0 else f"{width}'sd{value}"


def write_sv(q: dict, path: Path) -> None:
    rows = lambda matrix, width: ",\n".join(
        "        '{" + ", ".join(sv_literal(int(v), width) for v in row) + "}" for row in matrix)
    block = (
        "    // BEGIN WEIGHTS (written by tools/train.py: do not edit)\n"
        f"    localparam int HIDDEN_SHIFT = {q['shift']};\n"
        f"    localparam logic signed [7:0] W1 [N_HIDDEN][N_IN] = '{{\n{rows(q['w1'], 8)}\n    }};\n"
        f"    localparam logic signed [31:0] B1 [N_HIDDEN] = '{{"
        + ", ".join(sv_literal(int(v), 32) for v in q["b1"]) + "};\n"
        f"    localparam logic signed [7:0] W2 [N_OUT][N_HIDDEN] = '{{\n{rows(q['w2'], 8)}\n    }};\n"
        f"    localparam logic signed [31:0] B2 [N_OUT] = '{{"
        + ", ".join(sv_literal(int(v), 32) for v in q["b2"]) + "};\n"
        "    // END WEIGHTS\n")
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"    // BEGIN WEIGHTS.*?    // END WEIGHTS\n", re.S)
    if not pattern.search(text):
        raise SystemExit(f"{path}: no WEIGHTS markers")
    path.write_text(pattern.sub(lambda _: block, text), encoding="utf-8")


def main() -> None:
    digits = load_digits()
    x16 = digits.data.astype(np.int64)                    # pixels from 0 to 16
    x_train, x_test, y_train, y_test = train_test_split(x16, digits.target, test_size=0.2, random_state=0,
                                                        stratify=digits.target)
    params = train(x_train / 16.0, y_train)
    q = quantize(params, x_train)
    float_accuracy = np.mean(predict_float(params, x_test) == y_test)
    int_accuracy = np.mean(predict_int(q, x_test) == y_test)
    agreement = np.mean(predict_float(params, x_test) == predict_int(q, x_test))

    write_images(x_test, y_test, HERE / "src/custom/Digit_images.hpp")
    write_cpp(params, q, HERE / "src/custom/Mlp_weights.hpp")
    write_sv(q, HERE / "src/hw/Mlp_hw.sv")

    print(f"{len(y_test)} test images; hidden shift {q['shift']}")
    print(f"accuracy: float {float_accuracy:.4f}, int8 {int_accuracy:.4f}; float and int8 agree on {agreement:.4f}")


if __name__ == "__main__":
    main()
