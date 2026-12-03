# Synthesize with Odatix

[Odatix](https://github.com/jsaussereau/Odatix) (4.0.0 or later) runs FPGA synthesis and place and route over a
set of designs. Hulotte prepares its workspace, runs it on the blocks the simulation checked, and reports the
results. The [tutorial](../tutorial/check_and_synthesize.md) shows the whole loop; this page lists the options.

```sh
python -m pip install "hulotte[synth] @ git+https://github.com/madellimac/hulotte.git@dev"   # adds Odatix
```

Vivado is installed separately. Odatix is looked up in `HULOTTE_ODATIX`, then the `PATH`, then next to the Python
running Hulotte; `hulotte doctor` shows which one is used.

## `synth add`: prepare a block

```sh
hulotte synth add my_pipeline --name Decoder_hw
```

- The interface parameters are read from the adapter `src/custom/Decoder_hw.hpp` and written to
  `synth/odatix_userconfig/architectures/Decoder_hw/verified.txt`, the configuration Odatix substitutes into the
  top-level.
- By default the block is synthesized inside `src/hw/synth/Decoder_hw_synth_top.sv`, which registers every input
  and output. It is a measurement harness, not a functional wrapper; Verilator does not compile `src/hw/synth/`.
  `--no-wrap-io` synthesizes the block itself.
- Tool and target: Vivado and `xc7a100t-csg324-1` by default (`--tool`, `--target`).
- Files shared by all blocks are kept when they exist; the files of the block are only overwritten with
  `--force`.
- Odatix substitutes the parameters between `module <Top> #(` and `) (`: keep the module header as generated.

Commit `synth/`; `synth/work/` and `synth/results/` are ignored.

## `synth status`: is the RTL the one checked?

Compares each block with the record written by `mark_verified()`: `verified`, `MODIFIED` (with the changed files,
or parameters of `verified.txt` that differ from the check) or `never verified`. It exits with 1 unless every
block is verified.

## `synth run`: synthesize

```sh
hulotte synth run my_pipeline                                    # every block, frequencies of _settings.yml
hulotte synth run my_pipeline --name Decoder_hw --freq 100 --freq 200 --synth-only --yes
hulotte synth run my_pipeline --name Decoder_hw --fmax           # search the maximum frequency
hulotte synth run my_pipeline --dry-run                          # print the Odatix command only
```

- Refuses a block whose RTL is not the one the simulation checked; `--force` synthesizes it anyway, and the run
  is recorded as forced.
- Prints the Odatix command, then runs it in `synth/`; the exit code is the one of Odatix. Other options:
  `--target` (repeatable), `-j`.
- Jobs run again even when they already have results (Odatix `-o`): Odatix skips a finished job without looking
  at the RTL. `--reuse` lets it skip them anyway.
- Odatix runs its jobs in a session: Ctrl-C stops waiting, not the jobs. Use `odatix ps` and `odatix stop` from
  `synth/`.
- Each run is appended to `synth/results/hulotte_runs.yml`, for the report.

## `synth report`: combine cycles and results

```text
Block       Check     Target             Result  Fmax (MHz)      LUT  Reg  Condition       Latency           Interval  Throughput
Decoder_hw  verified  xc7a100t-csg324-1  yes     102.3 est.@100  84   118  Eb/N0 = 0.0 dB  17 cy = 166.1 ns  18 cy     5.685 Mframe/s
```

- One line per block, target and cycle point (mean cycles, with the range when they vary).
- **Fmax**: measured by `--fmax` when available; otherwise estimated from a fixed-frequency synthesis as
  1000 / (1000/f − worst slack), shown as `est.@f`. With several frequencies, the estimate comes from the
  highest one that meets timing, else from the lowest one.
- Area (LUT, registers, and BRAM and DSP in `report.yml`) and slack come from the last step each job reached.
- Latency in ns = cycles / Fmax; throughput = Fmax / interval, in frames per second.
- **Result** tells where the numbers come from: `yes` (the RTL the simulation checked), `STALE` (another RTL:
  run again), `forced`, `unchecked` (no check recorded) or `unknown` (Odatix run by hand).

`synth/report.yml` holds the same data and more (check, RTL hash, every metric): commit it.
