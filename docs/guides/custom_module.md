# Write a C++ module

A custom module is a StreamPU module written in C++: a software model, a reference, or any processing stage.

```sh
hulotte module add my_pipeline                       # assistant: asks the name and the types
hulotte module add my_pipeline --name Gain --yes     # without prompts
```

The assistant previews the files and the C++ to add to the chain, then asks before writing. It creates
`src/custom/Gain.hpp` and `src/custom/Gain.cpp`, and never modifies `main.cpp`: copy the include, the instance and
the bindings it prints.

## Task and sockets

A custom module has one task `process`, with an input socket `in` and an output socket `out`. By default both
carry `int` elements and have the same frame size:

```cpp
hulotte::module::Gain gain(frame_size);
source["generate::out_data"] = gain["process::in"];
gain["process::out"] = comparator["check::in_got"];
```

Choose other element types with `--in-type` and `--out-type` (an integer type of the stream interface, `float` or
`double`); the second constructor takes different frame sizes, `Gain gain(n_in, n_out)`:

```sh
# A decoder: n_in float LLRs in, n_out int32_t bits out.
hulotte module add my_pipeline --name My_decoder --in-type float --out-type int32_t --yes
```

## The processing

Write the processing of one frame in `process()`. The generated codelet calls it for every frame of a StreamPU
execution (`set_n_frames()`).

!!! warning "One producer per input"
    When inserting a module, replace the bindings of the path it takes; never connect two producers to the same
    input socket. New classes are in `hulotte::module`; the example `Pass_through` and `Comparator` of a new
    project are in `spu::module`.
