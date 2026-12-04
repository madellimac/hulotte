# fir_filter: instructions for coding agents

This is a [Hulotte](https://madellimac.github.io/hulotte/) project: a C++17/CMake StreamPU processing chain in
which hardware blocks, written in SystemVerilog and simulated by Verilator, are tested by the software around
them. This file is written by Hulotte (`hulotte update` rewrites it); put project notes elsewhere.

## Layout

| Path | Content | Who edits it |
|---|---|---|
| `src/main.cpp` | the chain: modules, socket bindings, execution, checks | you, by hand |
| `src/hw/<Block>.sv` | hardware blocks (one top-level per file, named like the file) | you |
| `src/custom/<Block>.hpp/.cpp` of a Verilator or cfunction module | generated adapters | Hulotte only |
| other `src/custom/*`, `*_impl.c` | custom C++ modules, C implementations | you |
| `CMakeLists.txt`, `AGENTS.md`, `.hulotte/generated.json` | generated | Hulotte only |
| `synth/` | Odatix workspace and simulation checks (`synth/verified/`) | Hulotte, then you |

## Rules

1. Add modules with `hulotte module add` (or the MCP tool `add_module`), never by copying an adapter. Hulotte
   does not edit `src/main.cpp`: insert the include, instance and bindings it prints, replacing the bindings of
   the path the module takes. Never bind two producers to the same input socket.
2. Hardware blocks use a Ready/Valid stream. Lane i of a beat occupies bits `[i*WIDTH +: WIDTH]`; `in_last` is
   high on the last input beat of a frame; the output side is always ready; outputs come out in frame order.
   Keep the module header (`module <Block> #(` ... `) (`) as generated: Odatix substitutes its parameters.
3. Every hardware block has a software reference in the chain and a comparator on their outputs. When the test
   passes, call `<block>.record_cycle_point("<condition>")` for each operating condition, then
   `<block>.mark_verified("<test>")`: only that RTL may be synthesized (`hulotte synth status`).
4. Do not edit generated files: run `hulotte update .` after upgrading Hulotte.
5. Synthesis (`hulotte synth run`) and `hulotte deps install` take minutes to hours: propose the command to
   the person instead of running it.

## Commands

```sh
cmake -S . -B build -DSTREAMPU_ROOT=<path>       # or -DAFF3CT_ROOT=<path> for AFF3CT modules
cmake --build build
ctest --test-dir build --output-on-failure        # or ./build/fir_filter
hulotte module list                               # StreamPU and AFF3CT modules of the catalog
hulotte graph .                                   # draws the chain: chain.svg
hulotte synth status .                            # is the RTL the one the simulation checked?
```

With the MCP server (`pip install "hulotte[mcp]"`, then `hulotte mcp`), the same operations are tools that
return structured data: `project_status`, `add_module`, `rtl_of_block`, `draw_chain`, `synthesis_status`...
