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
    output reg  [N*IN_W-1:0]    a_left,  // -> systolic_array.a_left
    output reg  [N*IN_W-1:0]    b_top    // -> systolic_array.b_top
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
    integer i, k;
    always @* begin
        a_left = 0;                      // defaults: zero outside the matrix,
        b_top  = 0;                      // and no latches
        for (i = 0; i < N; i = i + 1) begin
            k = t - i;
            if (t >= i && k < N) begin
                a_left[i*IN_W +: IN_W] = a_mem[i][k*IN_W +: IN_W];
                b_top [i*IN_W +: IN_W] = b_mem[k][i*IN_W +: IN_W];
            end
        end
    end

endmodule