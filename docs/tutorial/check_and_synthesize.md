# Check and synthesize

The numbers of a synthesis are only worth something for the RTL that passed the tests. Hulotte ties the two:
the simulation records which RTL it checked, and the synthesis refuses any other.

## Record the check

In `src/main.cpp`, store the cycle counts after the run, and mark the RTL as verified when the comparator found
no difference:

```cpp title="src/main.cpp" hl_lines="2 9"
filter_block.print_cycle_stats(std::cout);
filter_block.record_cycle_point("4 frames per execution");

if (comparator.has_errors())
{
    // ...
    return 1;
}
filter_block.mark_verified("main");
```

- `record_cycle_point(condition)` stores the current cycle counts under a name chosen by the test. Call it once
  per operating condition when the cycles depend on it, for instance per Eb/N0 for a decoder with early
  termination (`reset_cycle_stats()` in between).
- `mark_verified(test)` writes `synth/verified/Filter_block.yml`, to commit with the project:

```yaml title="synth/verified/Filter_block.yml"
module: "Filter_block"
test: "main"
date: "2026-12-03T11:13:20"
rtl_sha256: "2bd9f12de53b1b6407fb8b68715495a4d9d21a76cbce05dd74a458926c69319c"
rtl_files:
  "src/hw/Filter_block.sv": "285242ac69e9733c58ea583f88a5f83f5ca810dc3a9c5244a26b5acaba8dfab7"
parameters: {"IN_WIDTH": 32, "IN_LANES": 1, "OUT_WIDTH": 32, "OUT_LANES": 1}
cycles:
  - {"condition": "4 frames per execution", "frames": 12, "latency_min": 15, "latency_mean": 15, "latency_max": 15, "interval_min": 16, "interval_mean": 16, "interval_max": 16}
```

The hash covers every `.sv` under `src/hw/` (except `src/hw/synth/`); CMake computes it at configuration, so it
is always the one of the simulated RTL.

## Prepare the synthesis

```sh
hulotte synth add my_pipeline --name Filter_block --yes
```

```text
Odatix workspace of Filter_block in /home/me/my_pipeline/synth:
    synth/odatix.yml
    synth/synth_settings.yml
    synth/fmax_settings.yml
    synth/odatix_userconfig/targets/target_vivado.yml
    synth/.gitignore
    synth/odatix_userconfig/architectures/Filter_block/_settings.yml
    synth/odatix_userconfig/architectures/Filter_block/verified.txt
    src/hw/synth/Filter_block_synth_top.sv

Tool and target: vivado, xc7a100t-csg324-1
Top level: Filter_block_synth_top (registered inputs and outputs)
Checked configuration (verified.txt), read from src/custom/Filter_block.hpp:
    IN_WIDTH = 32, IN_LANES = 1, OUT_WIDTH = 32, OUT_LANES = 1

Commit synth/ (except synth/work and synth/results, ignored by synth/.gitignore).
```

The block is synthesized inside a wrapper that registers its inputs and outputs, so that the timing measured is
the one of the block, not of the paths to the pins (`--no-wrap-io` to synthesize the block alone). The target
and the tool are options: see [Synthesize with Odatix](../guides/synthesis.md).

## Is the RTL still the one checked?

```sh
hulotte synth status my_pipeline
```

```text
Filter_block  verified        main, 2026-12-03T11:13:20; 4 frames per execution: latency 15-15, interval 16-16
```

Edit the block without running the test again, and the status changes:

```text
Filter_block  MODIFIED        main, 2026-12-03T11:13:20; changed since the check: src/hw/Filter_block.sv
```

`synth status` then exits with 1, and `synth run` refuses:

```text
ERROR: Refusing to synthesize RTL that the simulation did not check (Filter_block: MODIFIED (main,
2026-12-03T11:13:20; changed since the check: src/hw/Filter_block.sv)). Run the test that calls
mark_verified(), or pass --force.
```

## Run the synthesis

Synthesis takes minutes to hours and needs Odatix and Vivado. `--dry-run` shows what would run:

```sh
hulotte synth run my_pipeline --dry-run
```

```text
Would run in synth/ (dry run, nothing was started):
    odatix synth -c odatix.yml -t vivado -a Filter_block/verified -o -E -Q
```

Then, on the machine with Vivado:

```sh
hulotte synth run my_pipeline                 # the frequencies of _settings.yml (100 MHz by default)
hulotte synth run my_pipeline --fmax          # or search the maximum frequency
```

## Read the report

```sh
hulotte synth report my_pipeline
```

The report combines the cycles of the check with the frequency and area found by Odatix. Here for the Hamming
(7,4) decoder of the ISTC 2027 challenge example, synthesized at 100 MHz on an Artix-7:

```text
Block       Check     Target             Result  Fmax (MHz)      LUT  Reg  Condition       Latency           Interval  Throughput
Decoder_hw  verified  xc7a100t-csg324-1  yes     102.3 est.@100  84   118  Eb/N0 = 0.0 dB  17 cy = 166.1 ns  18 cy     5.685 Mframe/s
```

- **Result** `yes`: these numbers come from the RTL the simulation checked.
- **Fmax** is estimated from the worst slack of the 100 MHz synthesis (`est.@100`); `--fmax` measures it.
- **Latency** in ns is cycles / Fmax, **throughput** is Fmax / interval.

The same data, with every metric, goes to `synth/report.yml`, to commit with the project.

That is the whole loop: change the RTL, run the test, synthesize, compare.
Going further: the [how-to guides](../guides/custom_module.md) and the [concepts](../concepts.md).
