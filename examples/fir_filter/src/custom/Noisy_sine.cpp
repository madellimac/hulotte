#include "Noisy_sine.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace hulotte::module {

Noisy_sine::Noisy_sine(int frame_size, double amplitude, double period, double noise_sigma, unsigned seed)
: spu::module::Stateful(), frame_size(frame_size), amplitude(amplitude), period(period), generator(seed),
  noise(0.0, noise_sigma)
{
    if (frame_size <= 0 || period <= 0)
        throw std::invalid_argument("Noisy_sine needs a positive frame size and period");

    this->set_name("Noisy_sine");
    this->set_short_name("Noisy_sine");

    auto& task = this->create_task("generate");
    auto output_socket = this->create_socket_out<int>(task, "out", frame_size);
    this->create_codelet(task, [output_socket](spu::module::Module& module, spu::runtime::Task& task, const size_t)
    {
        auto& source = static_cast<Noisy_sine&>(module);
        auto* output = static_cast<int*>(task[output_socket].get_dataptr());
        for (std::size_t f = 0; f < source.get_n_frames_per_wave(); ++f)
            source.generate(output + f * source.frame_size);
        return spu::runtime::status_t::SUCCESS;
    });
}

void Noisy_sine::generate(int* output)
{
    const double two_pi = 2.0 * std::acos(-1.0);
    for (int i = 0; i < frame_size; ++i, ++n_sample)
    {
        const double value = amplitude * std::sin(two_pi * static_cast<double>(n_sample) / period) + noise(generator);
        output[i] = static_cast<int>(std::clamp(std::lround(value), -32768L, 32767L));
    }
}

}
