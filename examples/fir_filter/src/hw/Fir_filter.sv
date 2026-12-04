// 15-tap low-pass FIR filter, Q15 coefficients (tools/coefficients.py), one sample per clock cycle.
//
// Ready/Valid stream interface driven by the hulotte::module::Fir_filter adapter: one 16-bit signed
// sample per beat on each side. The delay line is kept from one frame to the next, so consecutive
// frames form one continuous signal, as in src/custom/Fir_reference.cpp.
//
// Pipeline, three stages:
//   1. the accepted sample enters the delay line;
//   2. the 15 products coefficient x sample are registered;
//   3. their sum is rounded to the nearest integer (+2^14, then >> 15), saturated to 16 bits and
//      registered on the output.
module Fir_filter #(
    parameter int IN_WIDTH  = 16,
    parameter int IN_LANES  = 1,
    parameter int OUT_WIDTH = 16,
    parameter int OUT_LANES = 1
) (
    input  logic                           clk,
    input  logic                           reset,
    input  logic [IN_LANES*IN_WIDTH-1:0]   in_data,
    input  logic                           in_valid,
    input  logic                           in_last,
    output logic                           in_ready,
    output logic [OUT_LANES*OUT_WIDTH-1:0] out_data,
    output logic                           out_valid,
    input  logic                           out_ready
);

    timeunit 1ns;
    timeprecision 1ns;

    localparam int N_TAPS = 15;
    localparam int COEFF_WIDTH = 16;
    localparam int PRODUCT_WIDTH = IN_WIDTH + COEFF_WIDTH;
    localparam int SUM_WIDTH = PRODUCT_WIDTH + $clog2(N_TAPS);
    localparam logic signed [COEFF_WIDTH-1:0] COEFFS [N_TAPS] = '{
        16'sd144, 16'sd310, 16'sd789, 16'sd1620, 16'sd2698, 16'sd3784, 16'sd4593, 16'sd4892,
        16'sd4593, 16'sd3784, 16'sd2698, 16'sd1620, 16'sd789, 16'sd310, 16'sd144
    };
    localparam logic signed [OUT_WIDTH-1:0] OUT_MAX = {1'b0, {(OUT_WIDTH-1){1'b1}}};
    localparam logic signed [OUT_WIDTH-1:0] OUT_MIN = {1'b1, {(OUT_WIDTH-1){1'b0}}};

    logic signed [IN_WIDTH-1:0]      taps [N_TAPS];       // taps[0] is the newest sample
    logic signed [PRODUCT_WIDTH-1:0] products [N_TAPS];
    logic                            taps_valid, products_valid;
    logic signed [SUM_WIDTH-1:0]     sum, rounded;
    logic signed [OUT_WIDTH-1:0]     saturated;

    // The output side is always ready (the adapter never applies back-pressure).
    assign in_ready = !reset;
    wire accept = in_valid && in_ready;

    // Stage 1: delay line.
    always_ff @(posedge clk) begin
        if (reset) begin
            for (int k = 0; k < N_TAPS; k++)
                taps[k] <= '0;
            taps_valid <= 1'b0;
        end else begin
            if (accept) begin
                taps[0] <= $signed(in_data[IN_WIDTH-1:0]);
                for (int k = 1; k < N_TAPS; k++)
                    taps[k] <= taps[k-1];
            end
            taps_valid <= accept;
        end
    end

    // Stage 2: products.
    always_ff @(posedge clk) begin
        if (reset) begin
            products_valid <= 1'b0;
        end else begin
            for (int k = 0; k < N_TAPS; k++)
                products[k] <= PRODUCT_WIDTH'(taps[k]) * PRODUCT_WIDTH'(COEFFS[k]);
            products_valid <= taps_valid;
        end
    end

    // Stage 3: sum, rounding and saturation.
    always_comb begin
        sum = '0;
        for (int k = 0; k < N_TAPS; k++)
            sum += SUM_WIDTH'(products[k]);
        rounded = (sum + SUM_WIDTH'(1 << 14)) >>> 15;
        if (rounded > SUM_WIDTH'(OUT_MAX))
            saturated = OUT_MAX;
        else if (rounded < SUM_WIDTH'(OUT_MIN))
            saturated = OUT_MIN;
        else
            saturated = rounded[OUT_WIDTH-1:0];
    end

    always_ff @(posedge clk) begin
        if (reset) begin
            out_valid <= 1'b0;
            out_data <= '0;
        end else begin
            out_valid <= products_valid;
            out_data <= saturated;
        end
    end

    logic unused;
    assign unused = in_last ^ out_ready;

endmodule
