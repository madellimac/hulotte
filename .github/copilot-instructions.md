# Hulotte Copilot Instructions

## Overview

The active Hulotte workflow is a Python project generator for standalone C++17/CMake projects using StreamPU. The generated processing graph is explicit in `src/main.cpp` and can be edited directly.

The current generator creates a `Source_random<int>` source, a custom `PassThrough` module, and a `Comparator` that checks the output against the source. `hulotte.py module add <project>` creates custom C++ modules or StreamPU adapters for Verilator and prints snippets for manual integration. `hulotte.py deps install [--library streampu|aff3ct]/status` manages the pinned StreamPU or AFF3CT (with its embedded StreamPU) checkout and build under `dependencies/`, asking which library in a terminal; `hulotte.py doctor` checks build tools and dependency status. `hulotte.py module list` and `module add --type streampu|aff3ct` describe existing library modules from the JSON catalogs in `catalog/` without writing files. CMake discovers sources under `src/custom/` and enables Verilator when `src/hw/*.sv` files are present; generated projects use `STREAMPU_ROOT`, or `AFF3CT_ROOT` (which takes precedence) for AFF3CT. UART, Ethernet, and AFF3CT codecs beyond the initial catalog are not yet implemented in the active workflow.

## Repository layout

- `src/hulotte/`: the Python package, installable with `pip install .` (command `hulotte`, or `python -m hulotte`).
  - `cli.py`: the command line and all its functions.
  - `templates/`: Jinja2 templates of generated files and integration previews (`project`, `custom`, `verilator`, `cfunction`, `catalog`, `synth`).
  - `catalog/`: JSON descriptions (`streampu.json`, `aff3ct.json`) of existing library modules; `load_catalog()` validates them. Add socket names, sizes and types only after checking the library headers, and only for template instantiations the library actually compiles.
- `hulotte.py`: runs the package from a checkout without installing it (`python3 hulotte.py <command>`); tests load it with `runpy`.
- `pyproject.toml`: package metadata, dependencies (Jinja2, PyYAML), optional `synth` extra (Odatix), entry point.
- `tests/`: tests of the generator; native tests run when `HULOTTE_TEST_STREAMPU_ROOT` or `HULOTTE_TEST_AFF3CT_ROOT` is set.
- `doc/`: design specifications.
- `dependencies/`: StreamPU and AFF3CT checkouts installed by `hulotte deps install` when running from a checkout (otherwise under `HULOTTE_HOME` or `~/.local/share/hulotte`). Do not modify or translate upstream dependency contents.

## Active workflow conventions

- Keep the generated graph explicit and readable in C++ `main.cpp`; do not introduce a required GUI or an opaque intermediate format.
- Custom StreamPU modules should inherit from an appropriate StreamPU module base such as `spu::module::Stateful`.
- Connect tasks through StreamPU sockets, for example `source["task::socket"] = destination["task::socket"]`.
- Generated projects use CMake and resolve StreamPU through `STREAMPU_ROOT`, or AFF3CT (with its embedded StreamPU, never together with the standalone one) through `AFF3CT_ROOT`.
- Keep generated project files standalone and editable after initialization.
- Keep generated C++/CMake/SystemVerilog content in templates rather than inline Python strings. Render with `StrictUndefined` and resolve template paths relative to the package (`src/hulotte/`).

## Language

All Hulotte-maintained documentation, comments, and user-facing messages must be written in English. Preserve technical identifiers and third-party text as-is.

## Archived workflow

Legacy `add_*.py` scripts were designed to be idempotent using `--id` and content comparison:
- `0`: a change was applied successfully.
- `2`: no-op because the same resource already exists.
- `1`: validation error or conflicting resource.

These rules apply only when explicitly working on the archived scripts.
