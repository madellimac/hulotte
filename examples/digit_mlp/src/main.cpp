// Digit classifier example: a 64-16-10 perceptron with int8 weights in SystemVerilog, simulated by
// Verilator inside a StreamPU chain, checked image by image against its integer C++ reference, and
// compared with the float network it was quantized from.
//
//   Digit_source --image--+--> Mlp_hw (Verilator) --+--> Comparator <-- Mlp_reference <--+
//        |                |                         +--> Classification_monitor <-- Mlp_float
//        |                +-------------------------------------------------------------+
//        +--label--> Classification_monitor
//
// ./build/digit_mlp [--vcd]   (--vcd records traces/mlp_hw.vcd)
#include <streampu.hpp>

#include "Comparator.hpp"
#include "custom/Classification_monitor.hpp"
#include "custom/Digit_source.hpp"
#include "custom/Mlp_float.hpp"
#include "custom/Mlp_hw.hpp"
#include "custom/Mlp_reference.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

int main(int argc, char** argv) try
{
    const bool vcd = argc > 1 && std::string(argv[1]) == "--vcd";

    constexpr int n_pixels = 64;
    constexpr int images_per_execution = 8; // streamed back to back through the hardware

    // The test images are next to the sources, wherever the executable runs from (CTest runs it in build/).
    const auto example_dir = std::filesystem::path(__FILE__).parent_path().parent_path();
    hulotte::module::Digit_source source((example_dir / "data/digits_test.csv").string());
    hulotte::module::Mlp_hw mlp_hw(n_pixels, 1, vcd ? "traces/mlp_hw.vcd" : "");
    hulotte::module::Mlp_reference mlp_ref(n_pixels, 1);
    hulotte::module::Mlp_float mlp_float(n_pixels, 1);
    spu::module::Comparator comparator(1);
    hulotte::module::Classification_monitor monitor(48, "results/predictions.csv");

    source["generate::image"] = mlp_hw["simulate::input"];
    source["generate::image"] = mlp_ref["process::in"];
    source["generate::image"] = mlp_float["process::in"];
    source["generate::image"] = monitor["check::image"];
    source["generate::label"] = monitor["check::label"];
    mlp_ref["process::out"] = comparator["check::in_ref"];
    mlp_hw["simulate::output"] = comparator["check::in_got"];
    mlp_hw["simulate::output"] = monitor["check::hardware"];
    mlp_float["process::out"] = monitor["check::float"];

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

    // Every test image once: 360 images, 45 executions of 8.
    sequence.set_n_frames(images_per_execution);
    for (int execution = 0; execution < source.get_n_images() / images_per_execution; ++execution)
        sequence.exec_seq();

    mlp_hw.print_cycle_stats(std::cout);
    mlp_hw.record_cycle_point("one 8x8 image");
    monitor.print(std::cout);

    if (comparator.has_errors())
    {
        std::cerr << "[FAIL] the hardware and the integer C++ reference disagree on " << comparator.get_n_errors()
                  << " image(s)." << std::endl;
        return 1;
    }

    mlp_hw.mark_verified("digit_mlp");
    std::cout << "[PASS] The hardware classifies the " << comparator.get_frame_count()
              << " images exactly as its integer C++ reference." << std::endl;
    return 0;
}
catch (const std::exception& error)
{
    std::cerr << "[FAIL] " << error.what() << std::endl;
    return 1;
}
