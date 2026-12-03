#include "Digit_source.hpp"

#include <algorithm>
#include <fstream>
#include <sstream>
#include <stdexcept>

namespace hulotte::module {

namespace {
constexpr int n_pixels = 64;
}

Digit_source::Digit_source(const std::string& csv_path)
: spu::module::Stateful()
{
    std::ifstream csv(csv_path);
    if (!csv)
        throw std::runtime_error("Digit_source: cannot open " + csv_path + " (run from the example directory)");
    std::string line;
    std::getline(csv, line); // header
    while (std::getline(csv, line))
    {
        std::replace(line.begin(), line.end(), ',', ' ');
        std::istringstream fields(line);
        int value = 0;
        fields >> value;
        labels.push_back(value);
        for (int p = 0; p < n_pixels && fields >> value; ++p)
            pixels.push_back(value);
    }
    if (labels.empty() || pixels.size() != labels.size() * n_pixels)
        throw std::runtime_error("Digit_source: " + csv_path + " must hold a label and 64 pixels per line");

    this->set_name("Digit_source");
    this->set_short_name("Digit_source");

    auto& task = this->create_task("generate");
    auto image_socket = this->create_socket_out<int>(task, "image", n_pixels);
    auto label_socket = this->create_socket_out<int>(task, "label", 1);
    this->create_codelet(task, [image_socket, label_socket](spu::module::Module& module, spu::runtime::Task& task,
                                                            const size_t)
    {
        auto& source = static_cast<Digit_source&>(module);
        auto* images = static_cast<int*>(task[image_socket].get_dataptr());
        auto* labels = static_cast<int*>(task[label_socket].get_dataptr());
        for (std::size_t f = 0; f < source.get_n_frames_per_wave(); ++f)
            source.generate(images + f * n_pixels, labels + f);
        return spu::runtime::status_t::SUCCESS;
    });
}

int Digit_source::get_n_images() const
{
    return static_cast<int>(labels.size());
}

void Digit_source::generate(int* image, int* label)
{
    std::copy_n(pixels.begin() + static_cast<long>(next * n_pixels), n_pixels, image);
    *label = labels[next];
    next = (next + 1) % labels.size();
}

}
