# Digit classifier

A small neural network classifies 8x8 images of handwritten digits. Trained in Python, quantized to int8 and
written in SystemVerilog, it runs in Verilator inside a StreamPU chain next to two C++ models: the integer one,
which checks the hardware bit for bit, and the float one it was quantized from.

[:octicons-mark-github-16: examples/digit_mlp](https://github.com/madellimac/hulotte/tree/dev/examples/digit_mlp){ .md-button }

![Test images and the class found by the hardware](../assets/examples/digit_mlp/digits.svg)

*The first 48 test images and the class found by the hardware block. One mistake, in coral: an 8 read as a 1.*

| Network | Correct | Accuracy |
|---|---|---|
| float (C++, as trained) | 347 / 360 | 96.39 % |
| int8 in hardware (Verilator) | 346 / 360 | 96.11 % |

Quantizing to int8 costs one image out of 360; the hardware and its integer reference agree on all of them.

## The network

A perceptron with one hidden layer: 64 pixels (values 0 to 16) → 16 hidden neurons (ReLU) → 10 classes.
The example is self-contained: the weights and the 360 test images are in the code, and building it needs no
training and no data file. They come from `tools/train.py`, which trained the network in a few seconds with
numpy, then quantized it:

```text
acc1[n]  = b1[n] + Σp w1[n][p] · x[p]          w1: int8
h[n]     = clamp(acc1[n] >> 7, 0, 127)         ReLU and requantization to 7 bits
score[m] = b2[m] + Σn w2[m][n] · h[n]          w2: int8
class    = first index of the highest score
```

The script writes the same weights into `src/custom/Mlp_weights.hpp`, for the C++ models, and between two
markers of `src/hw/Mlp_hw.sv`, and the test images into `src/custom/Digit_images.hpp`: the hardware and its
reference cannot drift apart. Running it again gives the same weights, bit for bit.

## The chain

![StreamPU chain of the example](../assets/examples/digit_mlp/chain.svg)

*Drawn by `hulotte graph examples/digit_mlp`.*

Each image goes to the hardware block and to both C++ models; the comparator checks the hardware against the
integer model, and the monitor counts the correct answers of the hardware and of the float model.

The block was added with a stream of 8 pixels of 5 bits per beat, and a 4-bit class on the output, zero-extended:

```sh
hulotte module add examples/digit_mlp --type verilator --name Mlp_hw \
    --in-width 5 --in-lanes 8 --out-width 4 --out-unsigned
```

## The hardware

Sixteen multiply-accumulate units, one per hidden neuron, then ten, one per class. A small state machine
sequences them:

| State | Cycles | Work |
|---|---|---|
| `LOAD` | 1 per beat | accepts 8 pixels (`in_ready` is high only here) |
| `HIDDEN` | 8 per beat | one pixel per cycle into the 16 hidden accumulators |
| `RELU` | 1 | shift, clamp to 0..127 |
| `OUTPUT` | 16 | one hidden value per cycle into the 10 class accumulators |
| `ARGMAX` | 1 | the class goes out |

8 beats × 9 cycles + 1 + 16 + 1 = 90 cycles per image, the latency and the interval measured by the adapter:

```text
Mlp_hw: 360 frame(s), latency min/mean/max = 90/90/90 cycles, interval min/mean/max = 90/90/90 cycles
```

## The waveform

![Waveform of the first image](../assets/examples/digit_mlp/waveform.svg)

*The first image. The block accepts a beat only in `LOAD`: `in_ready` rises one cycle out of nine, and the
adapter holds the data meanwhile. After the last beat (`in_last`), 16 cycles of `OUTPUT`, then `out_valid`
gives class 7. State names shown with `vcd_to_svg.py --signal "TOP.Mlp_hw.state:enum=LOAD,HIDDEN,RELU,OUTPUT,ARGMAX"`.*

## Going further

The interval equals the latency: the block does not overlap two images. Two ideas to explore, with the
reference already in place to check them:

- pipeline the two layers, so that the hidden layer of image i+1 runs while the output layer finishes image i;
- process 8 pixels per cycle (128 multipliers) instead of one: 8 cycles per image for the hidden layer instead
  of 72, at a higher area, which `hulotte synth report` would measure.

## Data

The test part of the digits dataset of scikit-learn, from *Optical Recognition of Handwritten Digits*
(E. Alpaydin, C. Kaynak, UCI Machine Learning Repository, 1998, CC BY 4.0).
