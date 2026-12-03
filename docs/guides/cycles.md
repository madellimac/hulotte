# Measure cycles

A StreamPU execution processes `n_frames` frames (`sequence.set_n_frames(F)` for a whole graph, or
`module.set_n_frames(F)`). The Verilator adapter receives these F frames together and streams them back to back:
the block can accept frame f+1 while it still outputs frame f, as it would in a real pipeline.

For every frame, the adapter records:

- **the latency**: cycles from the first input beat accepted to the last output beat (0 for a combinational
  single-beat block);
- **the interval**: cycles between the first input beats of two consecutive frames of the same execution, the
  initiation interval in steady state.

```cpp
decoder.print_cycle_stats(std::cout);
```

```text
Filter_block: 12 frame(s), latency min/mean/max = 15/15/15 cycles, interval min/mean/max = 16/16/16 cycles
```

## Accessors

| Method | Returns |
|---|---|
| `get_latency_min()`, `get_latency_mean()`, `get_latency_max()` | latency in cycles |
| `get_interval_min()`, `get_interval_mean()`, `get_interval_max()` | interval in cycles |
| `get_frame_count()` | frames measured |
| `reset_cycle_stats()` | clears the counts |
| `record_cycle_point(condition)` | stores the current counts for the synthesis report |

## Stalls

Outputs must come out in frame order. A frame fails with an explicit error when no input or output transfer
happens during `get_stall_limit()` cycles (100000 by default, change it with `set_stall_limit()`), or when the
block outputs a frame before receiving its first input beat.

!!! tip "Throughput measurements"
    The example project enables the debug output of every task. Disable it, and the VCD recording, before
    measuring the throughput of the simulation itself.
