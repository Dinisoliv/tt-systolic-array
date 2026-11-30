`default_nettype none

module feeder #(
    parameter N     = 2,
    parameter IN_W  = 4,
    parameter CNT_W = 4                  // width of the cycle counter t
) (
    input  wire                 clk,
    input  wire                 rst_n,
    // ---- write port: one row of A or B per write ----
    input  wire                 we,      // write enable (one clock)
    input  wire                 sel_b,   // 0 = write a row of A, 1 = a row of B
    input  wire [$clog2(N)-1:0] row,     // which row
    input  wire [N*IN_W-1:0]    wdata,   // element c at wdata[c*IN_W +: IN_W]
    // ---- read side: skewed edges for the array ----
    input  wire [CNT_W-1:0]     t,       // current compute cycle
    output wire [N*IN_W-1:0]    a_left,  // -> systolic_array.a_left
    output wire [N*IN_W-1:0]    b_top    // -> systolic_array.b_top
);

    reg [N*IN_W-1:0] a_mem [0:N-1];      // a_mem[i] = row i of A
    reg [N*IN_W-1:0] b_mem [0:N-1];      // b_mem[k] = row k of B

    // ---- write logic ----
    integer r;
    always @(posedge clk) begin
        if (!rst_n) begin
            for (r = 0; r < N; r = r + 1) begin
                a_mem[r] <= 0;
                b_mem[r] <= 0;
            end
        end else if (we) begin
            if (sel_b) b_mem[row] <= wdata;
            else       a_mem[row] <= wdata;
        end
    end

    // ---- skewed read (combinational) ----
    // Row i of A and column i of B are both delayed by i cycles, so one loop
    // with k = t - i drives both edges:
    //   a_left row i = A[i][k]     b_top col i = B[k][i]
    // Every value here is CNT_W bits wide, so no widths are mixed.
    localparam RW = $clog2(N);
    localparam [CNT_W-1:0] N_T = N;          // N as a CNT_W-bit constant

    genvar gi;
    generate
        for (gi = 0; gi < N; gi = gi + 1) begin : g_skew
            localparam [CNT_W-1:0] I = gi;   // this row's skew, CNT_W bits
            wire [CNT_W-1:0] k     = t - I;  // element index (only used when valid)
            wire             started;        // t >= I (always true for row 0)
            if (gi == 0) begin : g_first
                assign started = 1'b1;
            end else begin : g_rest
                assign started = (t >= I);
            end
            wire             valid = started && (k < N_T);
            wire [RW-1:0]    ki    = k[RW-1:0];

            assign a_left[gi*IN_W +: IN_W] = valid ? a_mem[gi][ki*IN_W +: IN_W] : {IN_W{1'b0}};
            assign b_top [gi*IN_W +: IN_W] = valid ? b_mem[ki][gi*IN_W +: IN_W] : {IN_W{1'b0}};
        end
    endgenerate

endmodule
