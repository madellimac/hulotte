// FIR filter example: a 15-tap low-pass filter in SystemVerilog, simulated by Verilator inside a
// StreamPU chain and checked sample by sample against its C++ reference.
//
//   Noisy_sine --+--> Fir_filter (Verilator) --+--> Comparator <-- Fir_reference <--+
//                |                             +--> Signal_recorder                 |
//                +-------------------------------------------------------------------+
//
// ./build/fir_filter [--vcd]   (--vcd records traces/fir_filter.vcd)
#include <streampu.hpp>

#include "Comparator.hpp"
#include "custom/Fir_filter.hpp"
#include "custom/Fir_reference.hpp"
#include "custom/Noisy_sine.hpp"
#include "custom/Signal_recorder.hpp"

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

int main(int argc, char** argv) try
{
    const bool vcd = argc > 1 && std::string(argv[1]) == "--vcd";

    constexpr int frame_size = 64;          // samples per frame
    constexpr int frames_per_execution = 8; // streamed back to back through the hardware
    constexpr int executions = 32;          // 32 x 8 x 64 = 16384 samples

    hulotte::module::Noisy_sine source(frame_size, 8000.0, 100.0, 1500.0);
    hulotte::module::Fir_filter fir_hw(frame_size, vcd ? "traces/fir_filter.vcd" : "");
    hulotte::module::Fir_reference fir_ref(frame_size);
    spu::module::Comparator comparator(frame_size);
    hulotte::module::Signal_recorder recorder(frame_size, 600, "results/fir_signals.csv");

    source["generate::out"] = fir_hw["simulate::input"];
    source["generate::out"] = fir_ref["process::in"];
    source["generate::out"] = recorder["record::noisy"];
    fir_ref["process::out"] = comparator["check::in_ref"];
    fir_hw["simulate::output"] = comparator["check::in_got"];
    fir_hw["simulate::output"] = recorder["record::filtered"];

    std::vector<spu::runtime::Task*> first_tasks;
    first_tasks.push_back(&source("generate"));
    spu::runtime::Sequence sequence(first_tasks);

    // hulotte graph: write the chain as Graphviz DOT and stop, without running it.
    if (const char* graph_path = std::getenv("HULOTTE_GRAPH"))
    {
        std::ofstream graph_file(graph_path);
        sequence.export_dot(graph_file);
        return graph_file ? 0 : 1;
    }

    sequence.set_n_frames(frames_per_execution);
    for (int execution = 0; execution < executions; ++execution)
        sequence.exec_seq();

    fir_hw.print_cycle_stats(std::cout);
    fir_hw.record_cycle_point(std::to_string(frames_per_execution) + " frames of " + std::to_string(frame_size) +
                              " samples per execution");

    if (comparator.has_errors())
    {
        std::cerr << "[FAIL] " << comparator.get_n_errors() << " sample(s) differ from the C++ reference over "
                  << comparator.get_frame_count() << " frame(s)." << std::endl;
        return 1;
    }

    fir_hw.mark_verified("fir_filter");
    std::cout << "[PASS] The hardware filter matches the C++ reference on " << comparator.get_frame_count() * frame_size
              << " samples." << std::endl;
    return 0;
}
catch (const std::exception& error)
{
    std::cerr << "[FAIL] " << error.what() << std::endl;
    return 1;
}
