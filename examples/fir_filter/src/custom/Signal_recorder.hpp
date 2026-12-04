#pragma once

#include <streampu.hpp>
#include <string>
#include <vector>

namespace hulotte::module {

// Sink that records the first samples of two signals and writes them to a CSV file
// (columns n, noisy, filtered), for tools/plot_signals.py.
// Task "record": sockets "noisy" and "filtered" hold frame_size samples each.
class Signal_recorder : public spu::module::Stateful
{
public:
    Signal_recorder(int frame_size, int n_samples, std::string csv_path);
    ~Signal_recorder() override;

private:
    int frame_size;
    int n_samples;
    std::string csv_path;
    std::vector<int> noisy;
    std::vector<int> filtered;
    void record(const int* noisy_frame, const int* filtered_frame);
};

}
