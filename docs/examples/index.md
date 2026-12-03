# Examples

Complete projects, generated with Hulotte and built by the continuous integration. Each one lives in
[`examples/`](https://github.com/madellimac/hulotte/tree/dev/examples) and builds with the three usual commands.

<div class="grid cards" markdown>

-   [![FIR filter](../assets/examples/fir_filter/signals.svg)](fir_filter.md)

    ---

    **[FIR filter](fir_filter.md)**

    A low-pass filter in SystemVerilog cleans a noisy sine wave, checked sample by sample against its C++
    model. One sample per cycle, 16384 samples, bit-exact.

    `Verilator` `fixed point` `waveforms`

-   [![Digit classifier](../assets/examples/digit_mlp/digits.svg)](digit_mlp.md)

    ---

    **[Digit classifier](digit_mlp.md)**

    A small neural network with int8 weights reads handwritten digits, checked bit for bit against its C++
    model and compared with the float network it comes from. 96.1 % in hardware, 96.4 % in float.

    `Verilator` `neural network` `back-pressure`

</div>

Coming next: an error-correcting decoder with its error-rate curve.
