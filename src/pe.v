`default_nettype none

module pe #(
    parameter IN_W  = 4,
    parameter ACC_W = 12   
) (
    input  wire                    clk,
    input  wire                    rst_n,
    input  wire                    en,     // accumulate this cycle
    input  wire                    clr,    // clear accumulator (has priority over en)
    input  wire signed [IN_W-1:0]     a_in,   // from the left
    input  wire signed [IN_W-1:0]     b_in,   // from above
    output reg  signed [IN_W-1:0]     a_out,  // to the right
    output reg  signed [IN_W-1:0]     b_out,  // to below
    output reg  signed [ACC_W-1:0] acc
);

    // Product: combinational, signed x signed -> signed, 2*IN_W bits.
    wire signed [2*IN_W-1:0] prod = a_in * b_in;

    // Sign-extend the product to the accumulator width explicitly
    // (copy the sign bit into the new top bits).
    wire signed [ACC_W-1:0] prod_ext = {{(ACC_W-2*IN_W){prod[2*IN_W-1]}}, prod};

    always @(posedge clk) begin
        if (!rst_n) begin
            a_out <= 0;
            b_out <= 0;
            acc   <= 0;
        end else begin
            a_out <= a_in;          // pass data to the right neighbour
            b_out <= b_in;          // pass data to the neighbour below
            if (clr)
                acc <= 0;           // clear has priority
            else if (en)
                acc <= acc + prod_ext;  // MAC; wraps on overflow
        end
    end

endmodule
