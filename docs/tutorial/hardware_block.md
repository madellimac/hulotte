# A hardware block

We replace the software `Pass_through` by a SystemVerilog block, simulated by Verilator inside the same chain.

## Add the block

```sh
hulotte module add my_pipeline --type verilator --name Filter_block --yes
```

Without `--type` and `--yes`, the same command opens an assistant that asks for each choice and previews the
files before writing them. It creates three files and prints how to wire the block:

```text
Files to create in /home/me/my_pipeline:
    src/hw/Filter_block.sv
    src/custom/Filter_block.hpp
    src/custom/Filter_block.cpp

Stream interface:
    input   int, 1 element(s) of 32 bit(s) per beat
    output  int, 1 element(s) of 32 bit(s) per beat, sign-extended
    Lane 0 occupies the least significant bits of a beat.

Add this include to src/main.cpp:
    #include "custom/Filter_block.hpp"

Create the StreamPU adapter in main():
    hulotte::module::Filter_block filter_block(frame_size);
...
CMake will discover the new sources on the next build. main.cpp was not modified.
```

Hulotte never edits `main.cpp`: the chain stays yours.

## The block

`src/hw/Filter_block.sv` starts as a passthrough with a Ready/Valid stream on each side. This is the file you
rewrite with your design:

```systemverilog title="src/hw/Filter_block.sv"
module Filter_block #(
    parameter int IN_WIDTH  = 32,
    parameter int IN_LANES  = 1,
    parameter int OUT_WIDTH = 32,
    parameter int OUT_LANES = 1
) (
    input  logic                           clk,
    input  logic                           reset,
    input  logic [IN_LANES*IN_WIDTH-1:0]   in_data,
    input  logic                           in_valid,
    input  logic                           in_last,
    output logic                           in_ready,
    output logic [OUT_LANES*OUT_WIDTH-1:0] out_data,
    output logic                           out_valid,
    input  logic                           out_ready
);

    timeunit 1ns;
    timeprecision 1ns;

    // Passthrough example: replace with the hardware behavior.
    assign in_ready = !reset && out_ready;
    assign out_data = in_data;
    assign out_valid = !reset && in_valid;

endmodule
```

`in_last` marks the last beat of each frame. The adapter `hulotte::module::Filter_block` (in `src/custom/`)
turns StreamPU frames into beats, clocks the Verilator model, and turns the output beats back into a frame.
For buses of several elements per beat, narrower elements or different input and output sizes, see
[Describe a hardware stream](../guides/stream_interface.md).

## Put it in the chain

In `src/main.cpp`, include the adapter, replace the `Pass_through` instance and its two bindings, and print the
cycle counts after the run. We also process 4 frames per execution, so that the block receives them back to back:

```cpp title="src/main.cpp" hl_lines="1 4 8 9 11 14"
#include "custom/Filter_block.hpp"
// ...
spu::module::Source_random<int> source(frame_size);
hulotte::module::Filter_block filter_block(frame_size, "traces/filter_block.vcd");
spu::module::Comparator comparator(frame_size);

source["generate::out_data"] = comparator["check::in_ref"];
source["generate::out_data"] = filter_block["simulate::input"];
filter_block["simulate::output"] = comparator["check::in_got"];
// ...
sequence.set_n_frames(4);
for (int execution = 0; execution < 3; ++execution)
    sequence.exec_seq();
filter_block.print_cycle_stats(std::cout);
```

The second argument of the constructor is optional: it records the waveforms of the block in a VCD file.

## Build and run

```sh
cmake -S . -B build
cmake --build build
./build/my_pipeline
```

CMake finds the `.sv` file, runs Verilator and compiles the model with the chain:

```text
[ 78%] Built target VerilatorModel_Filter_block
[100%] Built target my_pipeline
```

With the task debug output turned off (`task->set_debug(false)` in `main.cpp`):

```text
Filter_block: 12 frame(s), latency min/mean/max = 15/15/15 cycles, interval min/mean/max = 16/16/16 cycles
[PASS] No mismatches over 12 frame(s).
```

- **Latency**: cycles from the first input beat of a frame to its last output beat.
- **Interval**: cycles between the first input beats of two consecutive frames, the initiation interval.

The comparator still checks every output against the source: the hardware block is tested by the software
chain. See [Measure cycles](../guides/cycles.md) for the accessors behind these numbers.

## Look at the waveforms

```sh
surfer traces/filter_block.vcd     # or: gtkwave traces/filter_block.vcd
```

The trace holds the clock, the reset, the stream signals and the internal signals of the block, with a
continuous time across frames. See [View waveforms](../guides/waveforms.md).

Next: [check the block and synthesize it](check_and_synthesize.md).
