#pragma once

#include <streampu.hpp>
#include <cstddef>
#include <array>
#include <cstdint>

namespace hulotte::module {

// Software reference of src/hw/Fir_filter.sv: the same 15-tap Q15 low-pass filter, bit for bit.
// Task "process": socket "in" holds n_in samples per frame, socket "out" n_out filtered samples
// (n_in == n_out). The delay line is kept from one frame to the next, as in the hardware.
class Fir_reference : public spu::module::Stateful
{
public:
    using in_t = int;
    using out_t = int;

    explicit Fir_reference(int frame_size); // as many output as input elements
    Fir_reference(int n_in, int n_out);
    Fir_reference* clone() const override;

private:
    static constexpr int n_taps = 15;
    int n_in;
    int n_out;
    std::array<int, n_taps> delay_line{}; // delay_line[0] is the newest sample
    void process(const in_t* input, out_t* output);
};

}
