# FIR filter

A 15-tap low-pass FIR filter written in SystemVerilog, simulated by Verilator inside a StreamPU chain, and
checked sample by sample against its C++ reference. Everything is in the code: building and running need
nothing else than StreamPU and Verilator. Documentation page, with the figures:
https://madellimac.github.io/hulotte/examples/fir_filter/

```text
Noisy_sine --+--> Fir_filter (Verilator) --+--> Comparator <-- Fir_reference <--+
             |                             +--> Signal_recorder                 |
             +-------------------------------------------------------------------+
```

| File | Content |
|---|---|
| `src/hw/Fir_filter.sv` | the filter: three pipeline stages, one sample per cycle |
| `src/custom/Fir_reference.cpp` | the same filter in C++, bit for bit |
| `src/custom/Noisy_sine.cpp` | source: a sine wave with Gaussian noise, 16-bit samples |
| `src/custom/Signal_recorder.cpp` | writes the first samples to `results/fir_signals.csv` |
| `src/main.cpp` | the chain |
| `tools/coefficients.py` | how the Q15 coefficients were computed (optional) |
| `tools/plot_signals.py` | plots the recorded signals (optional, matplotlib) |

The project was created with `hulotte init`, `hulotte module add --name Fir_reference` and
`hulotte module add --type verilator --name Fir_filter --in-width 16 --out-width 16`; the source and the
recorder are written by hand.

## Run it

```sh
export STREAMPU_ROOT=/path/to/streampu      # printed by `hulotte deps install`
cmake -S . -B build
cmake --build build
./build/fir_filter                         # --vcd also records traces/fir_filter.vcd
```

```text
Fir_filter: 256 frame(s), latency min/mean/max = 66/66/66 cycles, interval min/mean/max = 64/64/64 cycles
[PASS] The hardware filter matches the C++ reference on 16384 samples.
```

Then:

```sh
hulotte graph .                    # chain.svg
python tools/plot_signals.py       # signals.svg
hulotte synth status .             # the RTL checked by this run
```
