#include "Digit_source.hpp"
#include "Digit_images.hpp"

#include <algorithm>

namespace hulotte::module {

Digit_source::Digit_source()
: spu::module::Stateful()
{
    this->set_name("Digit_source");
    this->set_short_name("Digit_source");

    auto& task = this->create_task("generate");
    auto image_socket = this->create_socket_out<int>(task, "image", digits::n_pixels);
    auto label_socket = this->create_socket_out<int>(task, "label", 1);
    this->create_codelet(task, [image_socket, label_socket](spu::module::Module& module, spu::runtime::Task& task,
                                                            const size_t)
    {
        auto& source = static_cast<Digit_source&>(module);
        auto* images = static_cast<int*>(task[image_socket].get_dataptr());
        auto* labels = static_cast<int*>(task[label_socket].get_dataptr());
        for (std::size_t f = 0; f < source.get_n_frames_per_wave(); ++f)
            source.generate(images + f * digits::n_pixels, labels + f);
        return spu::runtime::status_t::SUCCESS;
    });
}

int Digit_source::get_n_images() const
{
    return digits::n_images;
}

void Digit_source::generate(int* image, int* label)
{
    std::copy(digits::images[next].begin(), digits::images[next].end(), image);
    *label = digits::labels[next];
    next = (next + 1) % digits::n_images;
}

}
