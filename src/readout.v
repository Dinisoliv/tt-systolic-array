`default_nettype none

module readout #(
    parameter N     = 2,
    parameter ACC_W = 12                    // must be <= 16
) (
    input  wire [N*N*ACC_W-1:0]  acc_flat,  // from systolic_array
    input  wire [$clog2(N*N):0]  rsel,      // from controller: {result index, hi}
    output wire [7:0]            dout       // -> uo_out
);

    wire                   hi  = rsel[0];
    wire [$clog2(N*N)-1:0] idx = rsel[$clog2(N*N):1];

    // 1. pick one accumulator (a 4:1 mux of 12-bit values)
    wire signed [ACC_W-1:0] acc = acc_flat[idx*ACC_W +: ACC_W];

    // 2. sign-extend to 16 bits: assigning a narrower signed wire to a
    //    wider signed wire copies the sign bit into the new top bits
    wire signed [15:0] acc16 = acc;

    // 3. pick the byte
    assign dout = hi ? acc16[15:8] : acc16[7:0];

endmodule