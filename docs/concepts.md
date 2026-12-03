# Concepts

## A generator, not a framework

Hulotte writes code and steps aside. A generated project is a plain C++17/CMake project that depends on StreamPU
(or AFF3CT) and Verilator, never on Hulotte or Python. You can stop using Hulotte at any time and keep the
project.

The chain is StreamPU code in `src/main.cpp`. Hulotte prints what to add there, but never edits it: no GUI, no
intermediate graph format, nothing hidden between you and the code you build.

## Who owns which file

| Files | Owner | `hulotte update` |
|---|---|---|
| `CMakeLists.txt`, adapters of Verilator and cfunction modules | Hulotte | rewritten from the current templates |
| `src/main.cpp`, `src/hw/*.sv`, custom modules, C implementations | you | never touched |
| `synth/` | both: Hulotte writes it, you tune it | never touched |
| `.hulotte/generated.json` | Hulotte: hashes of what it wrote | updated |

A file you edited by hand is only rewritten with `--force`, with a `.orig` copy.

## From frames to beats

StreamPU moves **frames**: arrays of elements, one per socket and per execution, or `F` frames at once after
`set_n_frames(F)`. Hardware moves **beats**: one bus word per clock cycle, when `valid` and `ready` are both high.

```mermaid
flowchart LR
    S["StreamPU socket<br/>F frames of N elements"] --> A["Verilator adapter<br/>(generated C++)"]
    A -- "in_data, in_valid, in_last<br/>lanes x width bits per beat" --> B["Your block<br/>src/hw/Block.sv"]
    B -- "out_data, out_valid" --> A
    A --> T["StreamPU socket<br/>F frames of K elements"]
    A -. "latency, interval" .-> C["cycle counts"]
    A -. "optional" .-> V["VCD trace"]
```

The adapter packs the elements of a frame into beats of `LANES` elements of `WIDTH` bits, raises `in_last` on the
last one, streams the `F` frames back to back, and unpacks the output beats into frames. It clocks the Verilator
model and counts cycles meanwhile. Each instance has its own simulation context, reset once at construction.

## The verification fingerprint

A synthesis result is only meaningful for the RTL that passed the tests. Hulotte links them by a hash:

```mermaid
flowchart TB
    R["src/hw/*.sv"] -- "SHA-256 at CMake configuration" --> H["RTL hash<br/>compiled into the simulation"]
    H --> M["mark_verified()<br/>when the test passes"]
    M --> Y["synth/verified/Block.yml<br/>hash, parameters, cycles"]
    Y --> S{"synth status"}
    R --> S
    S -- verified --> RUN["synth run"]
    S -- MODIFIED --> X["refused<br/>(or --force, recorded)"]
    RUN --> REP["synth report<br/>Result: yes / STALE / forced"]
```

- The hash covers every `.sv` under `src/hw/` except `src/hw/synth/`; CMake re-configures when one changes, so
  the simulation always carries the hash of the RTL it simulated.
- `mark_verified()` is called by your test, under your conditions: Hulotte does not decide what "passing" means.
- `synth report` tells, for every number, whether it comes from the checked RTL.

## Where Hulotte sits

```mermaid
flowchart LR
    subgraph sw [Software]
      SPU[StreamPU] --- AFF[AFF3CT]
    end
    subgraph hw [Hardware]
      VER[Verilator] --- ODX["Odatix / Vivado"]
    end
    HUL((Hulotte)) --> sw
    HUL --> hw
```

StreamPU runs the chain, AFF3CT provides communication modules, Verilator simulates the RTL, and Odatix drives
the synthesis tools. Hulotte generates the glue between them and keeps track of what was checked.
