`default_nettype none

module systolic_array #(
    parameter N     = 2,
    parameter IN_W  = 4,
    parameter ACC_W = 12
) (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 en,
    input  wire                 clr,
    input  wire [N*IN_W-1:0]    a_left,   // row i    = a_left[i*IN_W +: IN_W]
    input  wire [N*IN_W-1:0]    b_top,    // column j = b_top [j*IN_W +: IN_W]
    output wire [N*N*ACC_W-1:0] acc_flat  // PE(i,j)  = acc_flat[(i*N+j)*ACC_W +: ACC_W]
);

    // Internal "wiring grid": one wire between each pair of neighbours.
    // a_bus[i][j] is the a-value entering PE(i,j) from the left;
    // a_bus[i][N] is what falls off the right edge (unused).
    wire signed [IN_W-1:0] a_bus [0:N-1][0:N];
    // b_bus[i][j] is the b-value entering PE(i,j) from above;
    // b_bus[N][j] falls off the bottom edge (unused).
    wire signed [IN_W-1:0] b_bus [0:N][0:N-1];

    genvar i, j;
    generate
        // Edges: Row i's input enters at the left of column 0;
        // column i's input enters at the top of row 0.
        for (i = 0; i < N; i = i + 1) begin : g_edge
            assign a_bus[i][0] = a_left[i*IN_W +: IN_W];
            assign b_bus[0][i] = b_top [i*IN_W +: IN_W];
        end

        // Grid of PEs.
        for (i = 0; i < N; i = i + 1) begin : g_row
            for (j = 0; j < N; j = j + 1) begin : g_col
                pe #(.IN_W(IN_W), .ACC_W(ACC_W)) u_pe (
                    .clk   (clk),
                    .rst_n (rst_n),
                    .en    (en),
                    .clr   (clr),
                    .a_in  (a_bus[i][j]),      // from the left neighbour
                    .b_in  (b_bus[i][j]),      // from the neighbour above
                    .a_out (a_bus[i][j+1]),    // to the right neighbour
                    .b_out (b_bus[i+1][j]),    // to the neighbour below
                    .acc   (acc_flat[(i*N+j)*ACC_W +: ACC_W])
                );
            end
        end
    endgenerate

endmodule
