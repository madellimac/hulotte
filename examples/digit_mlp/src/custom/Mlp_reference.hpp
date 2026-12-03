#pragma once

#include <streampu.hpp>
#include <cstddef>
#include <cstdint>

namespace hulotte::module {

// Integer reference of src/hw/Mlp_hw.sv: the same int8 perceptron, bit for bit.
// Task "process": socket "in" holds the 64 pixels of an image (0 to 16), socket "out" its class.
class Mlp_reference : public spu::module::Stateful
{
public:
    using in_t = int;
    using out_t = int;

    explicit Mlp_reference(int frame_size); // as many output as input elements
    Mlp_reference(int n_in, int n_out);
    Mlp_reference* clone() const override;

private:
    int n_in;
    int n_out;
    void process(const in_t* input, out_t* output) const;
};

}
