// 64-16-10 perceptron with int8 weights, classifying 8x8 images of handwritten digits.
//
// Ready/Valid stream interface driven by the hulotte::module::Mlp_hw adapter:
//   input  8 pixels of 5 bits per beat (values 0 to 16), 8 beats per image, in_last on the last one;
//   output 1 beat per image, the class (4 bits).
// The weights come from tools/train.py, which also writes the C++ reference src/custom/Mlp_weights.hpp.
//
// Architecture: 16 multiply-accumulate units, one per hidden neuron, then 10, one per class.
//   LOAD    accept a beat of 8 pixels (in_ready high only here: the block applies back-pressure);
//   HIDDEN  8 cycles, one pixel per cycle into the 16 hidden accumulators;
//           back to LOAD for the next beat, or to RELU after the last one;
//   RELU    h = clamp(acc >>> HIDDEN_SHIFT, 0, 127);
//   OUTPUT  16 cycles, one hidden value per cycle into the 10 class accumulators;
//   ARGMAX  the first class of highest score goes out.
module Mlp_hw #(
    parameter int IN_WIDTH  = 5,
    parameter int IN_LANES  = 8,
    parameter int OUT_WIDTH = 4,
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

    localparam int N_IN = 64;
    localparam int N_HIDDEN = 16;
    localparam int N_OUT = 10;

    // BEGIN WEIGHTS (written by tools/train.py: do not edit)
    localparam int HIDDEN_SHIFT = 7;
    localparam logic signed [7:0] W1 [N_HIDDEN][N_IN] = '{
        '{8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0},
        '{8'sd0, 8'sd5, 8'sd18, 8'sd59, 8'sd89, 8'sd1, 8'sd51, -8'sd5, 8'sd0, 8'sd23, 8'sd36, 8'sd67, 8'sd32, 8'sd27, 8'sd43, -8'sd6, 8'sd0, 8'sd1, 8'sd12, -8'sd12, -8'sd54, 8'sd72, -8'sd16, -8'sd6, 8'sd0, 8'sd48, 8'sd49, 8'sd45, -8'sd28, 8'sd32, 8'sd11, 8'sd0, 8'sd0, -8'sd4, 8'sd25, -8'sd1, -8'sd54, 8'sd43, 8'sd54, 8'sd0, 8'sd0, -8'sd29, -8'sd28, -8'sd90, -8'sd38, 8'sd50, 8'sd26, 8'sd2, 8'sd0, -8'sd17, -8'sd22, -8'sd39, -8'sd6, -8'sd10, -8'sd15, -8'sd10, 8'sd0, 8'sd1, 8'sd21, 8'sd9, -8'sd9, -8'sd18, -8'sd38, -8'sd23},
        '{8'sd0, 8'sd0, -8'sd22, -8'sd39, 8'sd14, -8'sd8, 8'sd29, 8'sd5, 8'sd0, 8'sd14, -8'sd30, 8'sd4, -8'sd6, -8'sd49, 8'sd26, 8'sd5, 8'sd0, -8'sd30, -8'sd28, 8'sd9, -8'sd26, -8'sd25, 8'sd12, 8'sd3, 8'sd0, -8'sd13, 8'sd37, -8'sd20, -8'sd21, -8'sd2, 8'sd55, 8'sd0, 8'sd0, 8'sd23, 8'sd48, 8'sd19, 8'sd48, 8'sd47, 8'sd65, 8'sd0, 8'sd0, 8'sd60, 8'sd21, 8'sd39, 8'sd70, 8'sd32, 8'sd15, 8'sd1, 8'sd0, 8'sd30, -8'sd64, -8'sd16, 8'sd18, -8'sd37, -8'sd25, 8'sd1, 8'sd0, 8'sd0, -8'sd24, -8'sd30, -8'sd16, -8'sd28, -8'sd18, 8'sd0},
        '{8'sd0, -8'sd3, 8'sd11, 8'sd19, -8'sd85, 8'sd81, 8'sd23, -8'sd1, 8'sd1, -8'sd76, -8'sd55, -8'sd5, -8'sd2, 8'sd6, -8'sd40, 8'sd0, 8'sd1, 8'sd46, 8'sd29, 8'sd104, -8'sd16, -8'sd45, -8'sd17, 8'sd1, 8'sd0, 8'sd17, 8'sd81, 8'sd39, 8'sd47, 8'sd25, -8'sd16, 8'sd0, 8'sd0, 8'sd28, 8'sd92, 8'sd2, -8'sd12, 8'sd71, 8'sd29, 8'sd0, 8'sd0, -8'sd46, 8'sd37, 8'sd3, 8'sd42, 8'sd38, -8'sd30, -8'sd2, -8'sd1, -8'sd31, 8'sd10, 8'sd10, 8'sd0, -8'sd29, -8'sd22, 8'sd17, 8'sd0, -8'sd8, -8'sd4, 8'sd19, 8'sd23, -8'sd5, -8'sd5, 8'sd0},
        '{8'sd0, -8'sd6, -8'sd73, 8'sd79, 8'sd20, -8'sd82, -8'sd25, 8'sd0, 8'sd0, -8'sd27, 8'sd3, 8'sd11, -8'sd102, -8'sd36, -8'sd8, 8'sd2, 8'sd0, -8'sd9, 8'sd56, -8'sd12, 8'sd38, 8'sd19, 8'sd10, 8'sd2, 8'sd0, 8'sd50, 8'sd16, -8'sd52, 8'sd39, 8'sd5, 8'sd80, 8'sd0, 8'sd0, -8'sd12, -8'sd34, -8'sd45, 8'sd62, 8'sd28, 8'sd72, 8'sd0, 8'sd0, 8'sd28, -8'sd56, -8'sd127, -8'sd25, 8'sd13, 8'sd63, 8'sd4, 8'sd0, 8'sd29, 8'sd103, 8'sd39, -8'sd11, -8'sd40, 8'sd12, -8'sd14, 8'sd0, -8'sd7, 8'sd2, 8'sd4, -8'sd22, -8'sd13, -8'sd10, -8'sd19},
        '{8'sd0, 8'sd0, -8'sd3, -8'sd2, 8'sd3, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, -8'sd2, -8'sd11, 8'sd1, -8'sd7, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd3, -8'sd4, -8'sd10, -8'sd3, 8'sd2, 8'sd0, 8'sd0, 8'sd0, 8'sd0, -8'sd2, 8'sd8, 8'sd1, -8'sd1, 8'sd0, 8'sd0, 8'sd0, 8'sd2, -8'sd2, -8'sd3, -8'sd1, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd2, 8'sd0, -8'sd2, -8'sd10, -8'sd1, 8'sd0, 8'sd0, 8'sd0, -8'sd2, -8'sd3, 8'sd1, 8'sd6, -8'sd1, 8'sd0, 8'sd0, 8'sd0, -8'sd1, 8'sd4, -8'sd13, -8'sd10, 8'sd0, 8'sd0},
        '{8'sd0, 8'sd23, 8'sd32, -8'sd63, 8'sd2, 8'sd66, 8'sd5, -8'sd1, -8'sd3, -8'sd10, -8'sd18, -8'sd22, 8'sd37, 8'sd35, -8'sd1, 8'sd0, -8'sd1, 8'sd60, -8'sd40, 8'sd7, -8'sd43, -8'sd101, -8'sd66, -8'sd1, 8'sd0, -8'sd12, -8'sd23, -8'sd29, 8'sd43, -8'sd81, -8'sd72, 8'sd0, 8'sd0, 8'sd48, -8'sd7, -8'sd60, -8'sd5, 8'sd1, 8'sd30, 8'sd0, 8'sd0, 8'sd16, -8'sd15, 8'sd11, 8'sd79, 8'sd72, 8'sd61, -8'sd1, 8'sd0, -8'sd4, -8'sd18, -8'sd3, 8'sd73, 8'sd76, 8'sd20, -8'sd15, 8'sd0, 8'sd7, 8'sd61, 8'sd15, 8'sd39, 8'sd10, -8'sd12, -8'sd11},
        '{8'sd0, -8'sd4, 8'sd41, -8'sd3, -8'sd47, 8'sd48, 8'sd29, 8'sd6, 8'sd0, -8'sd31, 8'sd16, -8'sd5, -8'sd10, -8'sd41, -8'sd54, 8'sd6, 8'sd0, 8'sd21, 8'sd32, 8'sd70, 8'sd36, 8'sd20, -8'sd9, 8'sd5, 8'sd0, 8'sd3, 8'sd84, 8'sd25, 8'sd66, 8'sd43, 8'sd34, 8'sd0, 8'sd0, 8'sd15, 8'sd26, -8'sd23, 8'sd24, 8'sd36, 8'sd51, 8'sd0, 8'sd0, 8'sd9, -8'sd47, 8'sd39, 8'sd46, -8'sd21, -8'sd38, -8'sd5, 8'sd0, 8'sd14, -8'sd26, 8'sd15, -8'sd15, -8'sd59, -8'sd55, 8'sd26, 8'sd0, -8'sd5, 8'sd21, -8'sd15, -8'sd12, -8'sd30, 8'sd0, 8'sd16},
        '{8'sd0, 8'sd11, 8'sd63, 8'sd36, 8'sd30, 8'sd66, 8'sd46, 8'sd2, -8'sd3, 8'sd34, 8'sd42, 8'sd26, 8'sd64, -8'sd16, 8'sd6, 8'sd0, -8'sd1, -8'sd9, -8'sd11, 8'sd5, 8'sd35, -8'sd17, -8'sd10, -8'sd2, 8'sd0, -8'sd41, -8'sd45, -8'sd42, 8'sd49, 8'sd24, -8'sd34, 8'sd0, 8'sd0, -8'sd26, -8'sd19, 8'sd30, 8'sd51, 8'sd6, -8'sd20, 8'sd0, 8'sd0, -8'sd23, -8'sd37, 8'sd33, -8'sd30, -8'sd47, -8'sd33, -8'sd1, 8'sd1, -8'sd1, 8'sd19, 8'sd60, 8'sd29, 8'sd32, 8'sd34, 8'sd14, 8'sd0, 8'sd9, 8'sd69, 8'sd33, 8'sd35, 8'sd31, 8'sd31, 8'sd43},
        '{8'sd0, -8'sd25, -8'sd42, -8'sd59, -8'sd22, -8'sd37, -8'sd53, -8'sd2, 8'sd5, -8'sd57, -8'sd37, -8'sd31, -8'sd107, 8'sd35, 8'sd1, 8'sd2, 8'sd2, 8'sd23, 8'sd63, 8'sd48, 8'sd14, 8'sd9, 8'sd17, 8'sd3, 8'sd0, 8'sd49, 8'sd28, 8'sd113, 8'sd12, -8'sd1, 8'sd26, 8'sd0, 8'sd0, 8'sd18, 8'sd32, 8'sd39, 8'sd26, 8'sd6, -8'sd40, 8'sd0, 8'sd0, 8'sd28, 8'sd56, 8'sd62, 8'sd97, 8'sd19, 8'sd34, 8'sd2, -8'sd1, 8'sd22, 8'sd48, -8'sd50, -8'sd32, 8'sd13, 8'sd19, -8'sd7, 8'sd0, -8'sd14, -8'sd59, -8'sd9, 8'sd55, 8'sd13, -8'sd9, -8'sd16},
        '{8'sd0, -8'sd21, 8'sd23, 8'sd26, 8'sd24, -8'sd24, -8'sd32, -8'sd15, 8'sd1, 8'sd19, 8'sd49, 8'sd6, -8'sd26, 8'sd44, 8'sd13, -8'sd11, 8'sd1, 8'sd65, 8'sd69, 8'sd47, 8'sd48, 8'sd78, 8'sd16, -8'sd6, 8'sd0, 8'sd21, 8'sd24, 8'sd63, -8'sd25, 8'sd44, 8'sd15, 8'sd0, 8'sd0, -8'sd66, -8'sd42, 8'sd17, -8'sd47, -8'sd28, -8'sd61, 8'sd0, 8'sd0, 8'sd9, -8'sd37, -8'sd64, -8'sd69, -8'sd40, -8'sd58, -8'sd3, 8'sd0, 8'sd30, 8'sd17, -8'sd33, 8'sd41, 8'sd24, -8'sd12, 8'sd18, 8'sd0, -8'sd6, -8'sd2, 8'sd68, 8'sd58, 8'sd38, 8'sd26, 8'sd15},
        '{8'sd0, 8'sd5, -8'sd59, 8'sd32, -8'sd13, 8'sd38, -8'sd21, -8'sd5, -8'sd1, -8'sd16, -8'sd66, -8'sd64, 8'sd52, 8'sd39, 8'sd6, -8'sd5, -8'sd1, 8'sd37, -8'sd18, 8'sd58, 8'sd76, 8'sd7, 8'sd39, -8'sd3, 8'sd0, -8'sd31, -8'sd64, 8'sd30, 8'sd17, 8'sd9, -8'sd41, 8'sd0, 8'sd0, -8'sd29, 8'sd36, 8'sd54, 8'sd33, 8'sd8, -8'sd69, 8'sd0, 8'sd0, -8'sd25, -8'sd23, 8'sd25, 8'sd10, -8'sd28, -8'sd29, -8'sd3, 8'sd0, -8'sd7, -8'sd29, 8'sd25, 8'sd35, 8'sd64, 8'sd60, 8'sd25, 8'sd0, 8'sd5, -8'sd33, 8'sd3, 8'sd59, 8'sd35, 8'sd46, 8'sd41},
        '{8'sd0, -8'sd3, -8'sd18, -8'sd6, -8'sd5, -8'sd45, -8'sd46, 8'sd15, 8'sd0, 8'sd27, 8'sd12, 8'sd12, 8'sd48, -8'sd1, -8'sd26, 8'sd12, 8'sd0, -8'sd38, 8'sd4, -8'sd19, 8'sd0, 8'sd53, 8'sd70, 8'sd8, 8'sd0, -8'sd15, -8'sd25, -8'sd65, -8'sd79, 8'sd33, 8'sd84, 8'sd0, 8'sd0, 8'sd83, 8'sd9, -8'sd51, 8'sd23, 8'sd29, 8'sd15, 8'sd0, 8'sd0, 8'sd58, 8'sd84, 8'sd121, 8'sd36, -8'sd16, 8'sd30, 8'sd1, 8'sd0, 8'sd5, 8'sd85, 8'sd64, 8'sd52, -8'sd18, 8'sd2, -8'sd2, 8'sd0, 8'sd0, -8'sd36, -8'sd21, -8'sd3, -8'sd29, 8'sd16, 8'sd16},
        '{8'sd0, 8'sd0, 8'sd35, -8'sd35, 8'sd47, 8'sd4, 8'sd3, -8'sd3, 8'sd1, -8'sd9, 8'sd38, 8'sd46, -8'sd93, 8'sd0, 8'sd12, -8'sd1, 8'sd0, -8'sd13, 8'sd60, -8'sd65, -8'sd69, -8'sd70, -8'sd54, 8'sd1, 8'sd0, 8'sd46, 8'sd14, 8'sd14, -8'sd26, -8'sd54, -8'sd51, 8'sd0, 8'sd0, 8'sd27, 8'sd24, 8'sd19, 8'sd0, 8'sd2, 8'sd11, 8'sd0, 8'sd0, -8'sd12, 8'sd61, 8'sd17, 8'sd13, 8'sd47, 8'sd67, 8'sd7, 8'sd0, -8'sd14, 8'sd51, 8'sd10, -8'sd5, 8'sd71, 8'sd31, -8'sd34, 8'sd0, 8'sd0, 8'sd24, 8'sd56, 8'sd22, 8'sd54, -8'sd13, -8'sd40},
        '{8'sd0, 8'sd7, 8'sd17, 8'sd26, 8'sd76, 8'sd27, 8'sd11, 8'sd4, 8'sd2, 8'sd41, 8'sd47, 8'sd14, 8'sd31, 8'sd59, 8'sd61, 8'sd1, 8'sd1, -8'sd17, -8'sd72, -8'sd67, 8'sd75, 8'sd68, 8'sd26, -8'sd1, 8'sd0, -8'sd7, -8'sd34, 8'sd78, 8'sd59, -8'sd21, -8'sd20, 8'sd0, 8'sd0, -8'sd21, -8'sd17, 8'sd73, 8'sd72, -8'sd4, -8'sd28, 8'sd0, 8'sd0, 8'sd4, -8'sd54, -8'sd32, 8'sd36, 8'sd30, 8'sd29, -8'sd1, 8'sd0, 8'sd5, -8'sd7, -8'sd85, -8'sd47, -8'sd9, 8'sd21, -8'sd14, 8'sd0, 8'sd6, 8'sd7, 8'sd0, -8'sd5, -8'sd58, -8'sd43, -8'sd17},
        '{8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0, 8'sd0}
    };
    localparam logic signed [31:0] B1 [N_HIDDEN] = '{-32'sd82, 32'sd513, 32'sd291, -32'sd461, 32'sd484, -32'sd117, 32'sd576, -32'sd58, 32'sd367, 32'sd461, 32'sd137, -32'sd492, 32'sd2029, 32'sd1543, 32'sd947, -32'sd94};
    localparam logic signed [7:0] W2 [N_OUT][N_HIDDEN] = '{
        '{8'sd0, 8'sd63, -8'sd3, 8'sd7, -8'sd4, -8'sd5, -8'sd12, -8'sd44, -8'sd51, -8'sd28, 8'sd28, -8'sd30, 8'sd63, 8'sd18, -8'sd73, 8'sd0},
        '{8'sd0, -8'sd56, -8'sd74, 8'sd96, -8'sd32, -8'sd6, 8'sd26, 8'sd61, 8'sd12, 8'sd10, -8'sd4, 8'sd109, -8'sd20, -8'sd83, -8'sd55, 8'sd0},
        '{8'sd0, -8'sd68, -8'sd9, -8'sd95, -8'sd43, 8'sd1, -8'sd11, -8'sd58, 8'sd82, -8'sd76, 8'sd34, 8'sd34, 8'sd54, 8'sd10, -8'sd44, 8'sd0},
        '{8'sd0, 8'sd21, -8'sd17, -8'sd63, 8'sd110, 8'sd0, 8'sd102, -8'sd69, 8'sd18, -8'sd54, -8'sd43, 8'sd38, -8'sd66, -8'sd2, 8'sd68, 8'sd0},
        '{8'sd0, -8'sd30, 8'sd80, -8'sd12, 8'sd79, 8'sd0, 8'sd54, 8'sd78, -8'sd44, 8'sd50, -8'sd23, -8'sd38, 8'sd43, -8'sd27, -8'sd9, 8'sd0},
        '{8'sd0, 8'sd44, -8'sd7, 8'sd46, -8'sd29, 8'sd0, 8'sd56, 8'sd43, 8'sd36, -8'sd53, -8'sd5, -8'sd113, -8'sd90, 8'sd56, -8'sd39, 8'sd0},
        '{8'sd0, -8'sd8, -8'sd38, 8'sd45, 8'sd42, 8'sd0, 8'sd9, -8'sd43, -8'sd28, 8'sd57, -8'sd68, 8'sd22, -8'sd4, 8'sd69, -8'sd59, 8'sd0},
        '{8'sd0, 8'sd46, 8'sd36, -8'sd11, -8'sd39, 8'sd0, -8'sd47, 8'sd35, 8'sd32, -8'sd67, -8'sd83, -8'sd58, 8'sd68, -8'sd55, 8'sd45, 8'sd0},
        '{8'sd0, -8'sd17, -8'sd55, -8'sd45, -8'sd122, -8'sd4, -8'sd56, -8'sd51, -8'sd32, 8'sd87, 8'sd42, -8'sd9, 8'sd15, 8'sd34, 8'sd57, 8'sd0},
        '{8'sd0, 8'sd82, 8'sd22, -8'sd28, 8'sd43, 8'sd0, -8'sd127, -8'sd7, -8'sd5, -8'sd15, 8'sd95, 8'sd24, -8'sd92, -8'sd58, 8'sd26, 8'sd0}
    };
    localparam logic signed [31:0] B2 [N_OUT] = '{32'sd185, -32'sd271, 32'sd263, 32'sd116, -32'sd162, -32'sd30, -32'sd139, 32'sd238, 32'sd192, -32'sd160};
    // END WEIGHTS

    typedef enum logic [2:0] {LOAD, HIDDEN, RELU, OUTPUT, ARGMAX} state_t;
    state_t state;

    logic [IN_WIDTH-1:0]  pixels [IN_LANES];
    logic [2:0]           beat, lane;
    logic                 last_beat;
    logic [3:0]           k;
    logic signed [31:0]   acc1 [N_HIDDEN];
    logic [6:0]           h [N_HIDDEN];
    logic signed [31:0]   acc2 [N_OUT];
    logic [3:0]           best;
    logic signed [31:0]   shifted [N_HIDDEN];

    assign in_ready = !reset && state == LOAD;

    // First class of highest score.
    always_comb begin
        best = 4'd0;
        for (int m = 1; m < N_OUT; m++)
            if (acc2[m] > acc2[best])
                best = 4'(m);
    end

    always_comb
        for (int n = 0; n < N_HIDDEN; n++)
            shifted[n] = acc1[n] >>> HIDDEN_SHIFT;

    always_ff @(posedge clk) begin
        out_valid <= 1'b0;
        if (reset) begin
            state <= LOAD;
            beat <= '0;
            lane <= '0;
            last_beat <= 1'b0;
            k <= '0;
            out_data <= '0;
            for (int n = 0; n < N_HIDDEN; n++)
                acc1[n] <= B1[n];
        end else begin
            case (state)
                LOAD: if (in_valid) begin
                    for (int i = 0; i < IN_LANES; i++)
                        pixels[i] <= in_data[i*IN_WIDTH +: IN_WIDTH];
                    last_beat <= in_last;
                    lane <= '0;
                    state <= HIDDEN;
                end
                HIDDEN: begin
                    for (int n = 0; n < N_HIDDEN; n++)
                        acc1[n] <= acc1[n] + 32'(W1[n][{beat, lane}]) * 32'(signed'({1'b0, pixels[lane]}));
                    lane <= lane + 3'd1;
                    if (lane == 3'd7) begin
                        beat <= last_beat ? 3'd0 : beat + 3'd1;
                        state <= last_beat ? RELU : LOAD;
                    end
                end
                RELU: begin
                    for (int n = 0; n < N_HIDDEN; n++)
                        h[n] <= shifted[n] < 0 ? 7'd0 : shifted[n] > 127 ? 7'd127 : shifted[n][6:0];
                    for (int m = 0; m < N_OUT; m++)
                        acc2[m] <= B2[m];
                    k <= '0;
                    state <= OUTPUT;
                end
                OUTPUT: begin
                    for (int m = 0; m < N_OUT; m++)
                        acc2[m] <= acc2[m] + 32'(W2[m][k]) * 32'(signed'({1'b0, h[k]}));
                    k <= k + 4'd1;
                    if (k == 4'(N_HIDDEN - 1))
                        state <= ARGMAX;
                end
                ARGMAX: begin
                    out_data <= OUT_WIDTH'(best);
                    out_valid <= 1'b1;
                    for (int n = 0; n < N_HIDDEN; n++)
                        acc1[n] <= B1[n];
                    state <= LOAD;
                end
                default: state <= LOAD;
            endcase
        end
    end

    logic unused;
    assign unused = out_ready;

endmodule
