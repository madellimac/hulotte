# Update a project

Hulotte copies its templates into a project when it creates it or adds a module. An improvement of Hulotte
therefore reaches an existing project only when you update it:

```sh
hulotte update my_pipeline --check    # list the files Hulotte owns and their state; exit 1 if an update is available
hulotte update my_pipeline --diff     # show the diffs
hulotte update my_pipeline            # show the diffs, ask, then rewrite the files
```

## What is rewritten

| Rewritten | Never touched |
|---|---|
| `CMakeLists.txt` | `src/main.cpp` |
| adapters `src/custom/<Module>.hpp/.cpp` of Verilator and cfunction modules | `src/hw/*.sv` |
| | custom C++ modules |
| | `*_api.h` and `*_impl.c` of cfunction modules |
| | `README.md`, example modules, `synth/` |

The parameters of the rewritten files are read back from the existing ones: project and executable names,
element types, widths, lanes and sign extension.

## Files edited by hand

`.hulotte/generated.json` records the hash of every file Hulotte wrote: commit it. A file changed by hand since
it was generated is only rewritten with `--force`, and its previous content is kept in `<file>.orig`. In a
project older than this registry, every file is treated as unknown: its diff is shown and a `.orig` copy is kept.

After an update, configure again from an empty build directory.
