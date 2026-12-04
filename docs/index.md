---
hide:
  - navigation
  - toc
---

<div class="hulotte-hero" markdown>
![Hulotte](assets/logo.svg#only-light)
![Hulotte](assets/logo-dark.svg#only-dark)

<div markdown>
# Hulotte

**Hardware blocks in a StreamPU processing chain, from simulation to synthesis.**

Hulotte generates readable C++17/CMake projects for [StreamPU](https://github.com/aff3ct/streampu) and
[AFF3CT](https://github.com/aff3ct/aff3ct). Write a block in SystemVerilog, simulate it with Verilator inside the
software chain that tests it, then synthesize exactly the RTL that passed the test.
</div>
</div>

```sh
pip install "git+https://github.com/madellimac/hulotte.git@dev"
hulotte deps install        # pinned StreamPU (or AFF3CT)
hulotte init my_pipeline    # a project you can build right away
```

[Get started](tutorial/index.md){ .md-button .md-button--primary }
[Install](install.md){ .md-button }

## What it does

<div class="grid cards" markdown>

-   :material-graph-outline:{ .lg .middle } **The chain stays C++**

    ---

    No GUI and no intermediate format: the processing graph is plain StreamPU code in `src/main.cpp`, which
    you read, edit and version like any other source.

    [:octicons-arrow-right-24: First project](tutorial/first_project.md)

-   :material-chip:{ .lg .middle } **Hardware in the loop of the simulation**

    ---

    A SystemVerilog block becomes a StreamPU module through a generated Verilator adapter, with a Ready/Valid
    stream of configurable width and lanes.

    [:octicons-arrow-right-24: A hardware block](tutorial/hardware_block.md)

-   :material-timer-outline:{ .lg .middle } **Cycles measured, waveforms recorded**

    ---

    The adapter measures the latency and the initiation interval of every frame, and records a VCD readable by
    Surfer or GTKWave.

    [:octicons-arrow-right-24: Measure cycles](guides/cycles.md)

-   :material-check-decagram-outline:{ .lg .middle } **Synthesize what was tested**

    ---

    The simulation records the hash of the RTL it checked; Hulotte refuses to synthesize another one, runs
    Odatix and reports frequency, area, latency and throughput.

    [:octicons-arrow-right-24: Check and synthesize](tutorial/check_and_synthesize.md)

-   :material-puzzle-outline:{ .lg .middle } **StreamPU and AFF3CT modules**

    ---

    A catalog shows how to instantiate and bind sources, channels, modems, polar codecs and error counters,
    to build a complete error-rate simulation around the block.

    [:octicons-arrow-right-24: Use the catalog](guides/catalog.md)

-   :material-language-c:{ .lg .middle } **C code behind a fixed API**

    ---

    Third-party C code (contest entries, reference models) plugs into the chain through three functions,
    with no StreamPU or C++ knowledge.

    [:octicons-arrow-right-24: Wrap C code](guides/cfunction.md)

-   :material-robot-outline:{ .lg .middle } **Ready for coding agents**

    ---

    An MCP server and a Claude Code plugin let an assistant create blocks, wire them, check them and prepare
    their synthesis with the same method as you.

    [:octicons-arrow-right-24: Use with coding agents](guides/agents.md)

-   :material-image-multiple-outline:{ .lg .middle } **Examples**

    ---

    A FIR filter and a small neural network, each checked bit for bit against its C++ model, with their
    chains, signals and waveforms.

    [:octicons-arrow-right-24: Examples](examples/index.md)

</div>

## The workflow

```mermaid
flowchart LR
    A["hulotte init"] --> B["C++ chain<br/>src/main.cpp"]
    B --> C["hulotte module add<br/>--type verilator"]
    C --> D["simulate and check<br/>mark_verified()"]
    D --> E["hulotte synth add<br/>hulotte synth run"]
    E --> F["hulotte synth report<br/>Fmax, LUT, ns, frames/s"]
```

Hulotte is developed at the [IMS laboratory](https://www.ims-bordeaux.fr) (Bordeaux), CSN team, and serves the implementation challenge of ISTC 2027. Version 0.2.0 is in development on the `dev`
branch.
