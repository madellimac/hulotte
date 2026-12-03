# First project

## Generate the project

```sh
hulotte init my_pipeline
```

```text
Created project: /home/me/my_pipeline
Build with: cmake -S . -B build -DSTREAMPU_ROOT=/home/me/.local/share/hulotte/dependencies/streampu
For projects using AFF3CT modules, pass -DAFF3CT_ROOT=/home/me/.local/share/hulotte/dependencies/aff3ct instead
Then run: cmake --build build
```

`init` refuses a directory that is not empty. The project contains:

```text
my_pipeline/
├── CMakeLists.txt
├── README.md
└── src/
    ├── main.cpp           # the chain
    ├── Pass_through.hpp   # an example module, to replace
    ├── Pass_through.cpp
    ├── Comparator.hpp     # checks the output against the reference
    └── Comparator.cpp
```

## Read the chain

The whole processing graph is in `src/main.cpp`. A random source feeds the module under test and, as a
reference, the comparator; the comparator checks that the module returns its input unchanged:

```cpp title="src/main.cpp"
constexpr int frame_size = 16;
spu::module::Source_random<int> source(frame_size);
spu::module::Pass_through pass_through(frame_size);
spu::module::Comparator comparator(frame_size);

source["generate::out_data"] = comparator["check::in_ref"];
source["generate::out_data"] = pass_through["process::in"];
pass_through["process::out"] = comparator["check::in_got"];

std::vector<spu::runtime::Task*> first_tasks;
first_tasks.push_back(&source("generate"));
spu::runtime::Sequence sequence(first_tasks);

for (int frame = 0; frame < 3; ++frame)
    sequence.exec_seq();
```

A binding `a["task::socket"] = b["task::socket"]` connects two sockets. The `Sequence` runs the graph from its
first task; each `exec_seq()` processes one frame.

## Build, test and run

```sh
cd my_pipeline
cmake -S . -B build         # with STREAMPU_ROOT set, or -DSTREAMPU_ROOT=...
cmake --build build
ctest --test-dir build --output-on-failure
./build/my_pipeline
```

```text
100% tests passed, 0 tests failed out of 1
```

The example enables the debug output of every task, so the run prints each socket:

```text
# Source_random::generate(int32 out_data[16], uint32 out_count[1])
# {OUT} out_data  = [    0,     1,     1,     0,     1,     1,     1,     1,     1,     1,     1,     0,     0,     1,     0,     0]
# {OUT} out_count = [   16]
# Returned status: [0 'SUCCESS']
#
# Pass_through::process(const int32 in[16], int32 out[16])
# {IN}  in  = [    0,     1,     1,     0,     1,     1,     1,     1,     1,     1,     1,     0,     0,     1,     0,     0]
# {OUT} out = [    0,     1,     1,     0,     1,     1,     1,     1,     1,     1,     1,     0,     0,     1,     0,     0]
# Returned status: [0 'SUCCESS']
#
# Comparator::check(const int32 in_ref[16], const int32 in_got[16])
# ...
[PASS] No mismatches over 3 frame(s).
```

The program returns a non-zero exit code when the comparator finds a difference, which is what the CTest test
checks.

!!! tip
    CMake compiles every `.cpp` directly under `src/` and under `src/custom/`. Re-run `cmake -S . -B build`
    after adding or removing a file. The example modules can be deleted once `main.cpp` no longer uses them.

Next: [replace the example module by a hardware block](hardware_block.md).
