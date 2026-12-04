---
name: hulotte
description: Work on Hulotte projects, C++ StreamPU/AFF3CT processing chains with SystemVerilog blocks simulated by Verilator, checked against a software reference and synthesized with Odatix. Use when the user creates or edits such a project, adds a hardware or C++ module, wires a StreamPU chain, writes or debugs a Ready/Valid SystemVerilog block, measures cycles, reads waveforms, or prepares an FPGA synthesis of a block.
when_to_use: A directory with src/main.cpp, src/hw/*.sv and .hulotte/generated.json; mentions of hulotte, StreamPU, AFF3CT, Verilator adapter, mark_verified, synth status, Odatix; ISTC 2027 challenge decoders.
---

# Working on a Hulotte project

Hulotte generates C++17/CMake projects in which hardware blocks, written in SystemVerilog and simulated by
Verilator, run inside the StreamPU chain that tests them. Prefer the `hulotte` MCP tools, which return
structured data; the `hulotte` command does the same from a shell. Documentation:
https://madellimac.github.io/hulotte/

## First look at a project

1. `project_status` (or `hulotte synth status .`): modules, whether `build/` holds the executable, the state
   of the files Hulotte owns, and the check of each block (`verified`, `MODIFIED`, `never verified`).
2. `draw_chain` (after a build): the tasks, their sockets and every binding of the chain.
3. Read `src/main.cpp`: it is the chain, and the user's code.

If no StreamPU or AFF3CT is installed (`environment`), give the user `hulotte deps install --library streampu`
(or `aff3ct`): it builds a library for several minutes, so do not run it without their agreement.

## Who owns which file

| Files | Rule |
|---|---|
| `src/main.cpp`, `src/hw/*.sv`, custom modules, `*_impl.c` | the user's: edit them |
| `CMakeLists.txt`, adapters `src/custom/<Block>.hpp/.cpp` of Verilator and cfunction modules, `AGENTS.md` | Hulotte's: never edit; `update_project` rewrites them |
| `synth/verified/*.yml` | written by `mark_verified()` at run time: never write by hand |

## Adding a module

Use `add_module` (dry_run first if unsure), never copy an adapter by hand:

- `custom`: a C++ module, for a software model or reference. Task `process`, sockets `in` and `out`.
- `verilator`: a hardware block. Describe its stream: `in_type`/`out_type`, `in_width`/`out_width` (bits per
  element on the bus), `in_lanes`/`out_lanes` (elements per beat), `out_unsigned`. Task `simulate`, sockets
  `input` and `output`; the constructor takes `(n_in, n_out[, "traces/<block>.vcd"])`.
- `cfunction`: C code behind `create`/`process`/`destroy`, for third-party code.
- StreamPU and AFF3CT modules already exist: `catalog`, then `catalog_module` gives the include, constructor
  and sockets.

Then edit `src/main.cpp` yourself with the `integration` text: include, instance, and bindings
`a["task::socket"] = b["task::socket"]`. Replace the bindings of the path the module takes; an input socket has
exactly one producer, an output may feed several inputs.

## Writing a hardware block

The generated header must stay as it is (`module <Block> #(` parameters `) (` ports): Odatix substitutes the
parameters there. Protocol:

- input: a beat is accepted when `in_valid && in_ready`; lane i is `in_data[i*IN_WIDTH +: IN_WIDTH]`; `in_last`
  is high on the last beat of a frame; a frame shorter than a multiple of the lanes is zero-padded;
- output: `out_valid` for each beat, `out_ready` is always high (no back-pressure), frames in order, exactly
  `ceil(n_out / OUT_LANES)` beats per frame;
- the block may lower `in_ready` while it computes (back-pressure on the input is fine);
- state survives between frames (reset once at construction): reset what must be reset on `in_last` yourself;
- `rtl_of_block` returns the RTL and the interface its adapter expects.

## The check loop

Every hardware block needs a software reference fed by the same source, and a comparator on both outputs (the
project template has `Comparator`). Make the reference bit-exact when the block is integer (same rounding, same
saturation): a tolerance hides bugs.

```cpp
sequence.set_n_frames(F);                    // F frames back to back through the hardware
for (int i = 0; i < executions; ++i)
    sequence.exec_seq();
block.print_cycle_stats(std::cout);          // latency and interval, in cycles
block.record_cycle_point("<condition>");     // per operating condition (e.g. per Eb/N0)
if (!comparator.has_errors())
    block.mark_verified("<test name>");      // writes synth/verified/<Block>.yml
```

Build and run: `cmake -S . -B build -DSTREAMPU_ROOT=<path>`, `cmake --build build`, then `./build/<exe>` or
`ctest --test-dir build --output-on-failure`. A hardware frame that times out means a protocol error: record
the VCD (constructor argument) and read `in_valid`, `in_ready`, `in_last`, `out_valid` around the stall.

## Synthesis

1. `synthesis_add` (once per block) writes the Odatix workspace under `synth/`.
2. `synthesis_status` must say `verified`; otherwise run the test again. `--force` exists but marks the results
   as unverified: do not use it to get numbers for a report.
3. `synthesis_command` returns the command. Synthesis needs Vivado and takes minutes to hours: give the command
   to the user, do not run it without their agreement.
4. After the run, `synthesis_report`: Fmax (measured or estimated), LUT, registers, latency in ns, throughput.
   Trust only results marked `yes`; `STALE` means the RTL changed since.

## Keeping a project up to date

After upgrading Hulotte, `update_project` lists the files that differ from the current templates;
`update_project(apply=True)` rewrites them, keeps `.orig` copies of files edited by hand (only with `force`),
and the build directory must be configured again from scratch.
