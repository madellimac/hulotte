# Describe a hardware stream

By default a Verilator block exchanges one 32-bit `int` per beat on both sides, with as many output as input
elements. A hardware decoder usually differs: it reads N quantized LLRs, several per clock cycle, and returns K
bits. Describe each side with these options of `module add`:

| Option | Meaning | Default |
|---|---|---|
| `--in-type`, `--out-type` | C++ element type of the socket: `int`, `int8_t`, `uint8_t`, `int16_t`, `uint16_t`, `int32_t`, `uint32_t` | `int` |
| `--in-width`, `--out-width` | bits of one element on the bus | size of the type |
| `--in-lanes`, `--out-lanes` | elements per beat | 1 |
| `--out-unsigned` | zero-extend output elements | sign extension for a signed type wider than 1 bit |

```sh
# 16 LLRs of 6 bits per beat in, 8 decided bits per beat out.
hulotte module add my_pipeline --type verilator --name Decoder \
    --in-type int8_t --in-width 6 --in-lanes 16 --out-type int32_t --out-width 1 --out-lanes 8 --yes
```

## In SystemVerilog

The block receives `IN_WIDTH`, `IN_LANES`, `OUT_WIDTH` and `OUT_LANES` as parameters. Its buses are
`IN_LANES*IN_WIDTH` and `OUT_LANES*OUT_WIDTH` bits wide, lane 0 in the least significant bits; lane `i` occupies
bits `[i*WIDTH +: WIDTH]`. Buses wider than 64 bits are supported.

- `in_last` is high on the last input beat of each frame.
- A frame whose length is not a multiple of the lanes is padded with zeros.
- When both sides have the same format, the block starts as a passthrough example; otherwise it is a skeleton to
  complete.

## In C++

The adapter takes both frame sizes, in elements:

```cpp
hulotte::module::Decoder decoder(N, K);  // task "simulate", sockets "input" (N x int8_t) and "output" (K x int32_t)
```

The adapter streams the frames of an execution back to back and measures their cycles: see
[Measure cycles](cycles.md).
