#pragma once

#include <streampu.hpp>
#include <random>

namespace hulotte::module {

// Source of a noisy sine wave, cut into frames of 16-bit samples held in int.
// Task "generate": socket "out" holds frame_size samples. Consecutive frames continue the same
// signal: amplitude * sin(2 pi n / period) plus Gaussian noise, rounded and saturated to 16 bits.
class Noisy_sine : public spu::module::Stateful
{
public:
    Noisy_sine(int frame_size, double amplitude, double period, double noise_sigma, unsigned seed = 1);

private:
    int frame_size;
    double amplitude;
    double period;
    long long n_sample = 0;
    std::mt19937 generator;
    std::normal_distribution<double> noise;
    void generate(int* output);
};

}
