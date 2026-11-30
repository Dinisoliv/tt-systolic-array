/*
 * Copyright (c) 2026 Dinis Oliveira
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_dinisoliv_systolic_array (
    input  wire [7:0] ui_in,    // DIN: one row (two int4 values) per write
    output wire [7:0] uo_out,   // DOUT: selected result byte
    input  wire [7:0] uio_in,   // [6:5] op, [4:0] addr
    output wire [7:0] uio_out,  // [7] DONE
    output wire [7:0] uio_oe,   // 1 = output
    input  wire       ena,      // always 1 when powered; unused
    input  wire       clk,
    input  wire       rst_n
);

    localparam N     = 2;
    localparam IN_W  = 4;
    localparam ACC_W = 12;
    localparam CNT_W = 4;

    // ---- pin decode ----
    wire [1:0] op   = uio_in[6:5];
    wire [4:0] addr = uio_in[4:0];

    // ---- internal wires ----
    wire                  we, sel_b, en, clr, done;
    wire [$clog2(N)-1:0]  row;
    wire [CNT_W-1:0]      t;
    wire [$clog2(N*N):0]  rsel;
    wire [N*IN_W-1:0]     a_left, b_top;
    wire [N*N*ACC_W-1:0]  acc_flat;

    controller #(.N(N), .CNT_W(CNT_W)) u_ctrl (
        .clk(clk), .rst_n(rst_n),
        .op(op), .addr(addr),
        .we(we), .sel_b(sel_b), .row(row), .t(t),
        .en(en), .clr(clr),
        .done(done), .rsel(rsel)
    );

    feeder #(.N(N), .IN_W(IN_W), .CNT_W(CNT_W)) u_feed (
        .clk(clk), .rst_n(rst_n),
        .we(we), .sel_b(sel_b), .row(row), .wdata(ui_in),
        .t(t),
        .a_left(a_left), .b_top(b_top)
    );

    systolic_array #(.N(N), .IN_W(IN_W), .ACC_W(ACC_W)) u_array (
        .clk(clk), .rst_n(rst_n),
        .en(en), .clr(clr),
        .a_left(a_left), .b_top(b_top),
        .acc_flat(acc_flat)
    );

    readout #(.N(N), .ACC_W(ACC_W)) u_read (
        .acc_flat(acc_flat), .rsel(rsel),
        .dout(uo_out)
    );

    // ---- bidirectional pins: only uio[7] is an output ----
    assign uio_out = {done, 7'b0};
    assign uio_oe  = 8'b1000_0000;

    // Tell the linter these inputs are intentionally unused.
    wire _unused = &{ena, uio_in[7], 1'b0};

endmodule
