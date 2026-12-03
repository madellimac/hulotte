# Installation

Hulotte is a Python package that provides the `hulotte` command. The projects it generates are standalone
C++17/CMake projects: they build and run without Python or Hulotte.

## Requirements

| Tool | Version | Needed for |
|---|---|---|
| Python | 3.10 or later | the `hulotte` command |
| CMake | 3.20 or later | building StreamPU, AFF3CT and the projects |
| C++ compiler | C++17 (GCC, Clang) | the same |
| Git | any | `hulotte deps install` |
| Verilator | 5 or later | hardware blocks only |
| Odatix | 4.0.0 or later | synthesis only, with Vivado installed separately |
| Surfer or GTKWave | any | viewing waveforms, optional |

On Ubuntu:

```sh
sudo apt update
sudo apt install build-essential git cmake verilator
```

On macOS, with Homebrew:

```sh
brew install cmake verilator
```

Check that `cmake --version` prints 3.20 or later and `verilator --version` 5 or later; older distributions
package older versions (Ubuntu 22.04 ships Verilator 4), which then need to be installed from source.

## Install Hulotte

In a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "git+https://github.com/madellimac/hulotte.git@dev"
hulotte --version
```

To run synthesis, add the `synth` extra, which installs Odatix:

```sh
python -m pip install "hulotte[synth] @ git+https://github.com/madellimac/hulotte.git@dev"
```

From a checkout, `pip install -e .` installs it in editable mode, and `python3 hulotte.py <command>` runs it
without installing it.

## Install StreamPU or AFF3CT

A project uses either StreamPU alone, or AFF3CT, which embeds its own StreamPU. Hulotte installs the revision
it was tested with:

```sh
hulotte deps install --dry-run              # show the plan without changing files
hulotte deps install --library streampu     # StreamPU only
hulotte deps install --library aff3ct       # AFF3CT and its embedded StreamPU
hulotte deps status
hulotte doctor
```

Without `--library`, the command asks in a terminal. It clones the pinned revision, initializes the needed
submodules and builds a Release static library; it never uses `sudo`. Building AFF3CT compiles a large template
library and caps parallel jobs at 8.

The libraries go to `dependencies/` in:

1. `HULOTTE_HOME`, if set;
2. the checkout, when Hulotte runs from one (`python3 hulotte.py` or `pip install -e .`);
3. `~/.local/share/hulotte` otherwise (`$XDG_DATA_HOME/hulotte`).

`hulotte doctor` prints where they are, and `deps install` prints the option to pass to CMake:

```text
StreamPU installed at /home/me/.local/share/hulotte/dependencies/streampu
Configure generated projects with -DSTREAMPU_ROOT=/home/me/.local/share/hulotte/dependencies/streampu
```

Set it once in your shell, or pass it to CMake:

```sh
export STREAMPU_ROOT="$HOME/.local/share/hulotte/dependencies/streampu"
# or, for AFF3CT modules (takes precedence over STREAMPU_ROOT):
export AFF3CT_ROOT="$HOME/.local/share/hulotte/dependencies/aff3ct"
```

!!! note "x86-64"
    On x86-64, StreamPU, AFF3CT and the generated projects are compiled with `-march=native` (CMake option
    `HULOTTE_NATIVE_ARCH`). Without it, MIPP inside AFF3CT targets SSE2 only. The binaries then need a processor
    with the instruction set of the build machine. ARM machines need no option.

### Use your own StreamPU

Any built StreamPU source tree works; `STREAMPU_ROOT` must point to its root, where these two files exist:

- `$STREAMPU_ROOT/include/streampu.hpp`
- `$STREAMPU_ROOT/build/lib/libstreampu.a`

```sh
git clone --recursive https://github.com/aff3ct/streampu.git "$HOME/streampu"
git -C "$HOME/streampu" checkout b036089b872a950ae5fe6eae31e7963a4e043670
git -C "$HOME/streampu" submodule update --init --recursive
cmake -S "$HOME/streampu" -B "$HOME/streampu/build" -DCMAKE_BUILD_TYPE=Release -DSPU_COMPILE_STATIC_LIB=ON
cmake --build "$HOME/streampu/build" --parallel
export STREAMPU_ROOT="$HOME/streampu"
```

## Tested configuration

| Component | Version |
|---|---|
| StreamPU | `b036089b872a950ae5fe6eae31e7963a4e043670` |
| AFF3CT | v4.1.2, `60e113d4de30c6954e03ff31770741d28e6fcc07` |
| Continuous integration | Ubuntu, Python 3.10 and 3.13, Verilator from the distribution |
| Release checks | Linux, Python 3.12, CMake 3.28, GCC 13.3, Verilator 5.028 |

Next: [your first project](tutorial/first_project.md).
