#pragma once

#include <streampu.hpp>
#include <string>
#include <vector>

namespace hulotte::module {

// Source of the test images of data/digits_test.csv (written by train.py), one image per frame,
// from the first to the last, then again from the first.
// Task "generate": socket "image" holds 64 pixels (0 to 16), socket "label" the digit drawn.
class Digit_source : public spu::module::Stateful
{
public:
    explicit Digit_source(const std::string& csv_path);
    int get_n_images() const;

private:
    std::vector<int> pixels; // 64 per image
    std::vector<int> labels;
    std::size_t next = 0;
    void generate(int* image, int* label);
};

}
