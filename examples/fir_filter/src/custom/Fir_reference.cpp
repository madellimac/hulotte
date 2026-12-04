#include "Fir_reference.hpp"

#include <algorithm>
#include <stdexcept>

namespace hulotte::module {

Fir_reference::Fir_reference(int frame_size)
: Fir_reference(frame_size, frame_size)
{
}

Fir_reference::Fir_reference(int n_in, int n_out)
: spu::module::Stateful(), n_in(n_in), n_out(n_out)
{
    if (n_in <= 0 || n_out != n_in)
        throw std::invalid_argument("Fir_reference needs as many output as input samples");

    this->set_name("Fir_reference");
    this->set_short_name("Fir_reference");

    auto& task = this->create_task("process");
    auto input_socket = this->create_socket_in<in_t>(task, "in", n_in);
    auto output_socket = this->create_socket_out<out_t>(task, "out", n_out);
    this->create_codelet(task, [input_socket, output_socket](spu::module::Module& module, spu::runtime::Task& task, const size_t)
    {
        auto& custom_module = static_cast<Fir_reference&>(module);
        const auto* input = static_cast<const in_t*>(task[input_socket].get_dataptr());
        auto* output = static_cast<out_t*>(task[output_socket].get_dataptr());
        // StreamPU calls the codelet once per wave, which holds get_n_frames_per_wave() frames.
        for (std::size_t f = 0; f < custom_module.get_n_frames_per_wave(); ++f)
            custom_module.process(input + f * custom_module.n_in, output + f * custom_module.n_out);
        return spu::runtime::status_t::SUCCESS;
    });
}

Fir_reference* Fir_reference::clone() const
{
    auto* copy = new Fir_reference(*this);
    copy->deep_copy(*this);
    return copy;
}

namespace {
// Q15 coefficients, printed by tools/coefficients.py; the same as in src/hw/Fir_filter.sv.
constexpr std::array<int, 15> coefficients = {
    144, 310, 789, 1620, 2698, 3784, 4593, 4892, 4593, 3784, 2698, 1620, 789, 310, 144};
}

void Fir_reference::process(const in_t* input, out_t* output)
{
    for (int i = 0; i < n_in; ++i)
    {
        for (int k = n_taps - 1; k > 0; --k)
            delay_line[k] = delay_line[k - 1];
        delay_line[0] = input[i];

        std::int64_t sum = 0;
        for (int k = 0; k < n_taps; ++k)
            sum += static_cast<std::int64_t>(coefficients[k]) * delay_line[k];
        // Round to the nearest integer (arithmetic shift, as >>> in SystemVerilog), then saturate.
        const std::int64_t rounded = (sum + (1 << 14)) >> 15;
        output[i] = static_cast<out_t>(std::clamp<std::int64_t>(rounded, -32768, 32767));
    }
}

}
