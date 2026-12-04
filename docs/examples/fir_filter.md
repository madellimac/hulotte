# FIR filter

A 15-tap low-pass filter, written in SystemVerilog, cleans a noisy sine wave. Verilator simulates it inside a
StreamPU chain, where a C++ model of the same filter checks every output sample.

[:octicons-mark-github-16: examples/fir_filter](https://github.com/madellimac/hulotte/tree/dev/examples/fir_filter){ .md-button }

![Noisy input and filtered output](../assets/examples/fir_filter/signals.svg)

*The first 400 samples: the noisy input, and the output of the hardware block. The filter delays the signal
by 7 samples, half its length.*

## The chain

![StreamPU chain of the example](../assets/examples/fir_filter/chain.svg)

*Drawn by `hulotte graph examples/fir_filter`. The hardware block is in coral.*

The source feeds three modules: the hardware filter, its C++ reference, and a recorder. The comparator receives
both filtered signals and counts the samples that differ.

```cpp title="src/main.cpp"
source["generate::out"] = fir_hw["simulate::input"];
source["generate::out"] = fir_ref["process::in"];
source["generate::out"] = recorder["record::noisy"];
fir_ref["process::out"] = comparator["check::in_ref"];
fir_hw["simulate::output"] = comparator["check::in_got"];
fir_hw["simulate::output"] = recorder["record::filtered"];
```

## The hardware

The filter computes y[n] = Σ c[k] x[n−k] with 15 coefficients in Q15 (a low-pass at 0.05 of the sampling
frequency, Hamming window). The coefficients are written in the code;
`tools/coefficients.py` shows how they were computed. It is a three-stage pipeline that accepts one sample
per clock cycle:

1. the sample enters the delay line;
2. the 15 products are registered;
3. their sum is rounded, saturated to 16 bits and registered on the output.

```systemverilog title="src/hw/Fir_filter.sv (stage 3)"
always_comb begin
    sum = '0;
    for (int k = 0; k < N_TAPS; k++)
        sum += SUM_WIDTH'(products[k]);
    rounded = (sum + SUM_WIDTH'(1 << 14)) >>> 15;
    if (rounded > SUM_WIDTH'(OUT_MAX))
        saturated = OUT_MAX;
    else if (rounded < SUM_WIDTH'(OUT_MIN))
        saturated = OUT_MIN;
    else
        saturated = rounded[OUT_WIDTH-1:0];
end
```

The block was added with 16-bit elements on the bus:

```sh
hulotte module add examples/fir_filter --type verilator --name Fir_filter --in-width 16 --out-width 16
```

## The reference

`Fir_reference` is a custom C++ module that does the same arithmetic: same coefficients, same rounding, same
saturation, and a delay line kept from one frame to the next, as in the hardware. The comparison is therefore
exact, not within a tolerance:

```cpp title="src/custom/Fir_reference.cpp"
std::int64_t sum = 0;
for (int k = 0; k < n_taps; ++k)
    sum += static_cast<std::int64_t>(coefficients[k]) * delay_line[k];
const std::int64_t rounded = (sum + (1 << 14)) >> 15;
output[i] = static_cast<out_t>(std::clamp<std::int64_t>(rounded, -32768, 32767));
```

## Run it

```sh
cd examples/fir_filter
cmake -S . -B build
cmake --build build
./build/fir_filter --vcd
```

```text
Fir_filter: 256 frame(s), latency min/mean/max = 66/66/66 cycles, interval min/mean/max = 64/64/64 cycles
[PASS] The hardware filter matches the C++ reference on 16384 samples.
```

The chain processes 8 frames of 64 samples per execution, 32 times. A frame of 64 samples enters in 64 cycles
(interval 64: one sample per cycle) and its last output leaves 3 cycles after its last input, one per pipeline stage (latency 66).

## The waveform

![Waveform at the boundary between two frames](../assets/examples/fir_filter/waveform.svg)

*`traces/fir_filter.vcd` around the end of the first frame, drawn by `examples/tools/vcd_to_svg.py`.
`in_last` marks the last sample of the frame; the next frame enters on the following cycle, with no gap, and
the filtered output (coral) follows three cycles behind.*

## Synthesis

The run calls `mark_verified()`, so the RTL is ready for synthesis:

```sh
hulotte synth status examples/fir_filter
```

```text
Fir_filter  verified        fir_filter, 2026-12-03T11:47:16; 8 frames of 64 samples per execution: latency 66-66, interval 64-64
```

`hulotte synth add` then `hulotte synth run` give its frequency and area: see
[Check and synthesize](../tutorial/check_and_synthesize.md).
