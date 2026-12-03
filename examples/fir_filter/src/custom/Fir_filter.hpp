#pragma once

#include <streampu.hpp>
#include <cstddef>
#include <cstdint>
#include <iosfwd>
#include <memory>
#include <string>
#include <vector>

class VerilatedContext;
class VModel_Fir_filter;
class VerilatedVcdC;

namespace hulotte::module {

// StreamPU adapter around the Verilator model of src/hw/Fir_filter.sv.
// Task "simulate": socket "input" holds n_in elements of in_t per frame, socket "output"
// n_out elements of out_t. With set_n_frames(F), one execution streams F frames back to
// back through the model, which measures the latency and the initiation interval.
class Fir_filter : public spu::module::Stateful
{
public:
    using in_t = int;
    using out_t = int;
    static constexpr unsigned in_width = 16;   // bits per input element
    static constexpr unsigned in_lanes = 1;   // input elements per beat
    static constexpr unsigned out_width = 16; // bits per output element
    static constexpr unsigned out_lanes = 1; // output elements per beat

    explicit Fir_filter(int frame_size, const std::string& trace_path = "");
    Fir_filter(int n_in, int n_out, const std::string& trace_path = "");
    ~Fir_filter() override;
    Fir_filter* clone() const override;

    // Cycle counts accumulated over all simulated frames.
    // Latency: cycles from the first input beat accepted to the last output beat of a frame
    // (0 for a combinational single-beat block). Interval: cycles between the first input
    // beats of two consecutive frames of the same execution.
    std::uint64_t get_frame_count() const;
    std::uint64_t get_latency_min() const;
    std::uint64_t get_latency_max() const;
    double get_latency_mean() const;
    std::uint64_t get_interval_count() const;
    std::uint64_t get_interval_min() const;
    std::uint64_t get_interval_max() const;
    double get_interval_mean() const;
    void reset_cycle_stats();
    void print_cycle_stats(std::ostream& stream) const;

    // Store the current cycle counts under an operating condition chosen by the test, such as
    // "Eb/N0 = 6.0 dB": the number of cycles may depend on it (early termination of a decoder).
    // reset_cycle_stats() does not clear the stored points.
    void record_cycle_point(const std::string& condition);

    // Call it only when the test that checks this block passes. Writes
    // synth/verified/Fir_filter.yml in the project: SHA-256 of the RTL sources simulated by
    // Verilator (every .sv under src/hw except src/hw/synth), interface parameters, and the
    // recorded cycle points (the current counts if none was recorded). `hulotte synth status`
    // and `hulotte synth run` compare this file with the RTL. Commit it.
    void mark_verified(const std::string& test_name) const;

    // Cycles without any transfer before the frame is declared stalled.
    void set_stall_limit(std::uint64_t cycles);
    std::uint64_t get_stall_limit() const;

private:
    struct Cycle_range
    {
        std::uint64_t count = 0;
        std::uint64_t min = 0;
        std::uint64_t max = 0;
        std::uint64_t sum = 0;
        void add(std::uint64_t value);
    };

    struct Cycle_point
    {
        std::string condition;
        Cycle_range latency;
        Cycle_range interval;
    };

    Fir_filter(int n_in, int n_out, bool create_task, const std::string& trace_path);
    void process_frames(const in_t* input, out_t* output, std::size_t n_frames);
    void evaluate();

    int n_in;
    int n_out;
    std::uint64_t stall_limit = 100000;
    Cycle_range latency;
    Cycle_range interval;
    std::vector<Cycle_point> cycle_points;
    std::shared_ptr<const std::string> trace_reservation;
    std::unique_ptr<VerilatedContext> context;
    std::unique_ptr<VModel_Fir_filter> model;
    std::unique_ptr<VerilatedVcdC> trace;
};

}
