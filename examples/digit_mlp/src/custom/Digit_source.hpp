#pragma once

#include <streampu.hpp>

namespace hulotte::module {

// Source of the test images of Digit_images.hpp, one image per frame, from the first to the last, then
// again from the first.
// Task "generate": socket "image" holds 64 pixels (0 to 16), socket "label" the digit drawn.
class Digit_source : public spu::module::Stateful
{
public:
    Digit_source();
    int get_n_images() const;

private:
    std::size_t next = 0;
    void generate(int* image, int* label);
};

}
