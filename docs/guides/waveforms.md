# View waveforms

A Verilator adapter takes an optional VCD path as last constructor argument:

```cpp
hulotte::module::Filter_block filter_block(frame_size, "traces/filter_block.vcd");
```

Without it, tracing is disabled. Paths are relative to the working directory of the executable; parent
directories are created. Use a distinct path for each hardware instance: two active instances cannot share a
file, and a new run replaces the previous one.

```sh
cmake --build build
./build/my_pipeline                 # from the project directory, so traces/ is created there
surfer traces/filter_block.vcd      # or: gtkwave traces/filter_block.vcd
```

## What the trace holds

- The reset, the clock, the stream signals and the traceable internal signals of the block.
- A continuous time across frames, with a 1 ns resolution and 5 ns simulation steps (a nominal 100 MHz clock).
- The file is flushed after each frame and closed when the adapter is destroyed.

Temporary StreamPU clones do not record traces, and tracing of parallel workers is not supported. Viewers are
optional and never installed or launched by Hulotte. On a remote machine, copy the VCD locally or use a
graphical session.
