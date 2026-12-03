# Draw the chain

`hulotte graph` draws the StreamPU chain of a built project:

```sh
cmake --build build
hulotte graph my_pipeline                     # my_pipeline/chain.svg
hulotte graph my_pipeline -o chain.png        # .svg, .png, .pdf or .dot
```

![Chain of the FIR filter example](../assets/examples/fir_filter/chain.svg)

One box per task, with its input sockets on the left and its output sockets on the right. Verilator blocks are
in coral, C modules (`cfunction`) in violet, the other modules in teal. Graphviz must be installed
(`apt install graphviz`, `brew install graphviz`); without it, Hulotte writes the `.dot` file instead.

## How it works

The generated `src/main.cpp` contains these lines, right after the `Sequence` is built:

```cpp
// hulotte graph: write the chain as Graphviz DOT and stop, without running it.
if (const char* graph_path = std::getenv("HULOTTE_GRAPH"))
{
    std::ofstream graph_file(graph_path);
    sequence.export_dot(graph_file);
    return graph_file ? 0 : 1;
}
```

`hulotte graph` runs the executable with `HULOTTE_GRAPH` set, so the chain is exported without being
simulated, then redraws the DOT of StreamPU: it drops the addresses, the `status` sockets and the execution
order, which are meant for debugging. `--raw` keeps that DOT as it is.

A project generated before this command lacks these lines: `hulotte graph` prints them, to paste after the
`Sequence` (with `#include <cstdlib>` and `#include <fstream>`). The executable is looked up in `build/`;
`--build-dir` names another directory.
