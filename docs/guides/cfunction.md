# Wrap C code

A `cfunction` module calls C code through three functions, so that the code needs no StreamPU or C++ knowledge.
It suits code supplied by third parties, such as the entries of an implementation contest, or a C reference
model.

```sh
# Float LLRs in, int32_t bits out.
hulotte module add my_pipeline --type cfunction --name Soft_decoder --in-type float --out-type int32_t --yes
```

The command creates:

- `src/custom/soft_decoder_api.h`, which declares the API;
- `src/custom/soft_decoder_impl.c`, an example implementation that copies its input;
- the StreamPU adapter `Soft_decoder` (task `process`, sockets `in` and `out`).

```c title="src/custom/soft_decoder_api.h"
soft_decoder_state* soft_decoder_create(int n_in, int n_out);  /* NULL on failure */
int soft_decoder_process(soft_decoder_state* state, const float* in, int32_t* out);  /* 0 on success */
void soft_decoder_destroy(soft_decoder_state* state);
```

Replace the example with the real implementation, in C, or in a `.cpp` file that includes the header.

- Each instance and each StreamPU clone owns its own state: an implementation that keeps its working memory in
  the state is thread-safe.
- A non-zero return code from `process` stops the simulation with an error naming the code.
- The element types are those of the Verilator modules, plus `float` and `double`.
- Generated projects compile `src/custom/*.c`; projects generated before this feature need
  [an update](update.md).
