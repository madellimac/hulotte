# Development

## Layout

```text
hulotte/
├── src/hulotte/
│   ├── cli.py          # command line, prompts, validation, file creation
│   ├── catalog/        # StreamPU and AFF3CT modules, one JSON file each
│   └── templates/      # Jinja2 templates of everything Hulotte generates
├── tests/              # unittest suite
├── docs/               # this site (MkDocs Material)
└── hulotte.py          # runs the command from a checkout, without installing it
```

Templates, by kind of output:

- `templates/project/`: the C++/CMake project and its README;
- `templates/custom/`: custom C++ modules;
- `templates/verilator/`: SystemVerilog blocks and StreamPU adapters;
- `templates/cfunction/`: C API headers, example implementations and adapters;
- `templates/synth/`: the Odatix workspace of a block and its synthesis wrapper.

Templates use explicit rendering contexts and `StrictUndefined`: a missing variable is an error, not silently
incomplete code.

## Tests

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

The native tests compile generated projects; they run when a built StreamPU is given, and the RTL and VCD tests
when Verilator is installed:

```sh
HULOTTE_TEST_STREAMPU_ROOT="$PWD/dependencies/streampu" python -m unittest discover -s tests -v
```

Continuous integration (GitHub Actions) runs the generator tests on Python 3.10 and 3.13, installs the wheel in
a fresh environment, and runs the native tests against StreamPU with Verilator.

## This site

```sh
python -m pip install -e ".[docs]"
mkdocs serve          # http://127.0.0.1:8000, reloads on change
mkdocs build --strict
```

The [command line reference](reference/cli.md) is generated from the parser of `hulotte` by
`docs/hooks/cli_reference.py`.
