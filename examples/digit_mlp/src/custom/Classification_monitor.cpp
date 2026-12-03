#include "Classification_monitor.hpp"

#include <filesystem>
#include <fstream>
#include <iomanip>
#include <ostream>

namespace hulotte::module {

namespace {
constexpr int n_pixels = 64;
}

Classification_monitor::Classification_monitor(int n_recorded, std::string csv_path)
: spu::module::Stateful(), n_recorded(n_recorded), csv_path(std::move(csv_path))
{
    this->set_name("Classification_monitor");
    this->set_short_name("Classification_monitor");

    auto& task = this->create_task("check");
    auto image_socket = this->create_socket_in<int>(task, "image", n_pixels);
    auto label_socket = this->create_socket_in<int>(task, "label", 1);
    auto hardware_socket = this->create_socket_in<int>(task, "hardware", 1);
    auto float_socket = this->create_socket_in<int>(task, "float", 1);
    this->create_codelet(task, [=](spu::module::Module& module, spu::runtime::Task& task, const size_t)
    {
        auto& monitor = static_cast<Classification_monitor&>(module);
        const auto* images = static_cast<const int*>(task[image_socket].get_dataptr());
        const auto* labels = static_cast<const int*>(task[label_socket].get_dataptr());
        const auto* hardware = static_cast<const int*>(task[hardware_socket].get_dataptr());
        const auto* float_classes = static_cast<const int*>(task[float_socket].get_dataptr());
        for (std::size_t f = 0; f < monitor.get_n_frames_per_wave(); ++f)
            monitor.check(images + f * n_pixels, labels[f], hardware[f], float_classes[f]);
        return spu::runtime::status_t::SUCCESS;
    });
}

void Classification_monitor::check(const int* image, int label, int hardware, int float_class)
{
    ++n_images;
    hardware_correct += hardware == label;
    float_correct += float_class == label;
    if (static_cast<int>(records.size()) < n_recorded)
    {
        std::vector<int> record{label, hardware, float_class};
        record.insert(record.end(), image, image + n_pixels);
        records.push_back(std::move(record));
    }
}

int Classification_monitor::get_n_images() const
{
    return n_images;
}

double Classification_monitor::get_hardware_accuracy() const
{
    return n_images ? static_cast<double>(hardware_correct) / n_images : 0.0;
}

double Classification_monitor::get_float_accuracy() const
{
    return n_images ? static_cast<double>(float_correct) / n_images : 0.0;
}

void Classification_monitor::print(std::ostream& stream) const
{
    stream << std::fixed << std::setprecision(2) << n_images << " images: hardware (int8) " << hardware_correct
           << " correct, " << 100.0 * get_hardware_accuracy() << " %; float " << float_correct << " correct, "
           << 100.0 * get_float_accuracy() << " %" << std::endl;
}

Classification_monitor::~Classification_monitor()
{
    if (csv_path.empty() || records.empty())
        return;
    const auto parent = std::filesystem::path(csv_path).parent_path();
    if (!parent.empty())
        std::filesystem::create_directories(parent);
    std::ofstream csv(csv_path);
    csv << "label,hardware,float";
    for (int p = 0; p < n_pixels; ++p)
        csv << ",p" << p;
    csv << '\n';
    for (const auto& record : records)
    {
        for (std::size_t i = 0; i < record.size(); ++i)
            csv << (i ? "," : "") << record[i];
        csv << '\n';
    }
}

}
