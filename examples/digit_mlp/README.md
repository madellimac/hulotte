# Digit classifier

A small neural network, a 64-16-10 perceptron with int8 weights, classifies 8x8 images of handwritten digits.
It is written in SystemVerilog, simulated by Verilator inside a StreamPU chain, checked image by image against
its integer C++ reference, and compared with the float network it was quantized from. Everything is in the code, weights and test images:
building and running need nothing else than StreamPU and Verilator, and no training. Documentation page, with
the figures: https://madellimac.github.io/hulotte/examples/digit_mlp/

```text
Digit_source --image--+--> Mlp_hw (Verilator) --+--> Comparator <-- Mlp_reference <--+
     |                |                         +--> Classification_monitor <-- Mlp_float
     |                +-------------------------------------------------------------+
     +--label--> Classification_monitor
```

| File | Content |
|---|---|
| `src/hw/Mlp_hw.sv` | the network: 16 then 10 multiply-accumulate units, 90 cycles per image |
| `src/custom/Mlp_reference.cpp` | the same integer network in C++, bit for bit |
| `src/custom/Mlp_float.cpp` | the float network before quantization |
| `src/custom/Mlp_weights.hpp` | float and int8 weights |
| `src/custom/Digit_images.hpp` | the 360 test images and their labels |
| `src/custom/Digit_source.cpp` | source: one test image per frame |
| `src/custom/Classification_monitor.cpp` | accuracy of both networks; records predictions |
| `tools/train.py` | how the weights and images were made (optional: numpy, scikit-learn) |
| `tools/plot_digits.py` | draws the recorded images with their predictions (optional, matplotlib) |

The project was created with `hulotte init`, `hulotte module add --name Mlp_reference`,
`hulotte module add --name Mlp_float` and
`hulotte module add --type verilator --name Mlp_hw --in-width 5 --in-lanes 8 --out-width 4 --out-unsigned`;
the source and the monitor are written by hand.

## Run it

```sh
export STREAMPU_ROOT=/path/to/streampu      # printed by `hulotte deps install`
cmake -S . -B build
cmake --build build
./build/digit_mlp                          # --vcd also records traces/mlp_hw.vcd
```

```text
Mlp_hw: 360 frame(s), latency min/mean/max = 90/90/90 cycles, interval min/mean/max = 90/90/90 cycles
360 images: hardware (int8) 346 correct, 96.11 %; float 347 correct, 96.39 %
[PASS] The hardware classifies the 360 images exactly as its integer C++ reference.
```

To train again (a few seconds, same result), then rebuild: `pip install numpy scikit-learn && python tools/train.py`.

## Data

The images are the test part (20 %, `random_state=0`) of the digits dataset shipped with scikit-learn, a copy
of the test set of *Optical Recognition of Handwritten Digits* (E. Alpaydin, C. Kaynak, UCI Machine Learning
Repository, 1998, https://doi.org/10.24432/C50P49), licensed under CC BY 4.0.
