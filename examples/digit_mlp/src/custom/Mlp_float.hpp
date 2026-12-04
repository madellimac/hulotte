#pragma once

#include <streampu.hpp>
#include <cstddef>
#include <cstdint>

namespace hulotte::module {

// Float model of the perceptron, as trained by tools/train.py, before quantization.
// Task "process": socket "in" holds the 64 pixels of an image (0 to 16), socket "out" its class.
class Mlp_float : public spu::module::Stateful
{
public:
    using in_t = int;
    using out_t = int;

    explicit Mlp_float(int frame_size); // as many output as input elements
    Mlp_float(int n_in, int n_out);
    Mlp_float* clone() const override;

private:
    int n_in;
    int n_out;
    void process(const in_t* input, out_t* output) const;
};

}
