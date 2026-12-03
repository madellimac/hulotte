#include "Signal_recorder.hpp"

#include <filesystem>
#include <fstream>
#include <stdexcept>

namespace hulotte::module {

Signal_recorder::Signal_recorder(int frame_size, int n_samples, std::string csv_path)
: spu::module::Stateful(), frame_size(frame_size), n_samples(n_samples), csv_path(std::move(csv_path))
{
    if (frame_size <= 0 || n_samples < 0)
        throw std::invalid_argument("Signal_recorder needs a positive frame size");

    this->set_name("Signal_recorder");
    this->set_short_name("Signal_recorder");

    auto& task = this->create_task("record");
    auto noisy_socket = this->create_socket_in<int>(task, "noisy", frame_size);
    auto filtered_socket = this->create_socket_in<int>(task, "filtered", frame_size);
    this->create_codelet(task, [noisy_socket, filtered_socket](spu::module::Module& module, spu::runtime::Task& task,
                                                               const size_t)
    {
        auto& recorder = static_cast<Signal_recorder&>(module);
        const auto* noisy_frames = static_cast<const int*>(task[noisy_socket].get_dataptr());
        const auto* filtered_frames = static_cast<const int*>(task[filtered_socket].get_dataptr());
        for (std::size_t f = 0; f < recorder.get_n_frames_per_wave(); ++f)
            recorder.record(noisy_frames + f * recorder.frame_size, filtered_frames + f * recorder.frame_size);
        return spu::runtime::status_t::SUCCESS;
    });
}

void Signal_recorder::record(const int* noisy_frame, const int* filtered_frame)
{
    for (int i = 0; i < frame_size && static_cast<int>(noisy.size()) < n_samples; ++i)
    {
        noisy.push_back(noisy_frame[i]);
        filtered.push_back(filtered_frame[i]);
    }
}

Signal_recorder::~Signal_recorder()
{
    if (csv_path.empty() || noisy.empty())
        return;
    const auto parent = std::filesystem::path(csv_path).parent_path();
    if (!parent.empty())
        std::filesystem::create_directories(parent);
    std::ofstream csv(csv_path);
    csv << "n,noisy,filtered\n";
    for (std::size_t n = 0; n < noisy.size(); ++n)
        csv << n << ',' << noisy[n] << ',' << filtered[n] << '\n';
}

}
