#pragma once

#include <streampu.hpp>
#include <iosfwd>
#include <string>
#include <vector>

namespace hulotte::module {

// Counts the correct answers of the hardware and float classifiers, and records the first images with
// their predictions in a CSV file (label, hardware, float, then 64 pixels), for tools/plot_digits.py.
// Task "check": sockets "image" (64 pixels), "label", "hardware" and "float" (1 class each).
class Classification_monitor : public spu::module::Stateful
{
public:
    Classification_monitor(int n_recorded, std::string csv_path);
    ~Classification_monitor() override;

    int get_n_images() const;
    double get_hardware_accuracy() const;
    double get_float_accuracy() const;
    void print(std::ostream& stream) const;

private:
    int n_recorded;
    std::string csv_path;
    int n_images = 0;
    int hardware_correct = 0;
    int float_correct = 0;
    std::vector<std::vector<int>> records;
    void check(const int* image, int label, int hardware, int float_class);
};

}
