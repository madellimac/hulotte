#include "Mlp_float.hpp"
#include "Mlp_weights.hpp"

#include <algorithm>
#include <stdexcept>

namespace hulotte::module {

Mlp_float::Mlp_float(int frame_size)
: Mlp_float(frame_size, frame_size)
{
}

Mlp_float::Mlp_float(int n_in, int n_out)
: spu::module::Stateful(), n_in(n_in), n_out(n_out)
{
    if (n_in != mlp::n_in || n_out != 1)
        throw std::invalid_argument("Mlp_float takes 64 pixels and returns 1 class");

    this->set_name("Mlp_float");
    this->set_short_name("Mlp_float");

    auto& task = this->create_task("process");
    auto input_socket = this->create_socket_in<in_t>(task, "in", n_in);
    auto output_socket = this->create_socket_out<out_t>(task, "out", n_out);
    this->create_codelet(task, [input_socket, output_socket](spu::module::Module& module, spu::runtime::Task& task, const size_t)
    {
        auto& custom_module = static_cast<Mlp_float&>(module);
        const auto* input = static_cast<const in_t*>(task[input_socket].get_dataptr());
        auto* output = static_cast<out_t*>(task[output_socket].get_dataptr());
        // StreamPU calls the codelet once per wave, which holds get_n_frames_per_wave() frames.
        for (std::size_t f = 0; f < custom_module.get_n_frames_per_wave(); ++f)
            custom_module.process(input + f * custom_module.n_in, output + f * custom_module.n_out);
        return spu::runtime::status_t::SUCCESS;
    });
}

Mlp_float* Mlp_float::clone() const
{
    auto* copy = new Mlp_float(*this);
    copy->deep_copy(*this);
    return copy;
}

void Mlp_float::process(const in_t* input, out_t* output) const
{
    std::array<float, mlp::n_hidden> hidden{};
    for (int n = 0; n < mlp::n_hidden; ++n)
    {
        float acc = mlp::b1_float[n];
        for (int p = 0; p < mlp::n_in; ++p)
            acc += mlp::w1_float[n * mlp::n_in + p] * (static_cast<float>(input[p]) / 16.0f);
        hidden[n] = std::max(acc, 0.0f);
    }
    int best = 0;
    float best_score = 0.0f;
    for (int m = 0; m < mlp::n_out; ++m)
    {
        float score = mlp::b2_float[m];
        for (int n = 0; n < mlp::n_hidden; ++n)
            score += mlp::w2_float[m * mlp::n_hidden + n] * hidden[n];
        if (m == 0 || score > best_score)
        {
            best = m;
            best_score = score;
        }
    }
    output[0] = best;
}

}
