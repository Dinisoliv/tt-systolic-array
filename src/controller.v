`default_nettype none

module controller #(
    parameter N     = 2,
    parameter CNT_W = 4                    // width of the cycle counter t
) (
    input  wire                   clk,
    input  wire                   rst_n,
    // ---- from the pins ----
    input  wire [1:0]             op,      // uio[6:5]
    input  wire [4:0]             addr,    // uio[4:0]
    // ---- to the feeder ----
    output wire                   we,
    output wire                   sel_b,
    output wire [$clog2(N)-1:0]   row,
    output reg  [CNT_W-1:0]       t,
    // ---- to the array ----
    output wire                   en,
    output wire                   clr,
    // ---- status / readout ----
    output reg                    done,    // -> uio[7]
    output reg  [$clog2(N*N):0]   rsel     // {result index, hi/lo byte}
);

    localparam OP_NOP = 2'b00, OP_WRITE = 2'b01, OP_COMPUTE = 2'b10, OP_READ = 2'b11;
    localparam RW     = $clog2(N);         // row-address bits
    localparam LAST_T = 3*N - 3;           // last compute cycle

    localparam S_IDLE = 2'd0, S_CLEAR = 2'd1, S_RUN = 2'd2;
    reg [1:0] state;

    // ---- 1. synchronise op, then detect the NOP -> command edge ----
    reg [1:0] op_s1, op_s2, op_prev;
    always @(posedge clk) begin
        if (!rst_n) begin
            op_s1 <= OP_NOP; op_s2 <= OP_NOP; op_prev <= OP_NOP;
        end else begin
            op_s1   <= op;                 // may go metastable
            op_s2   <= op_s1;              // safe to use
            op_prev <= op_s2;              // last cycle's command
        end
    end
    wire cmd         = (op_s2 != OP_NOP) && (op_prev == OP_NOP);  // one-cycle pulse
    wire cmd_write   = cmd && (op_s2 == OP_WRITE);
    wire cmd_compute = cmd && (op_s2 == OP_COMPUTE);
    wire cmd_read    = cmd && (op_s2 == OP_READ);

    // ---- 2. combinational outputs ----
    assign we    = cmd_write && (state == S_IDLE);   // ignore writes while running
    assign row   = addr[RW-1:0];
    assign sel_b = addr[RW];
    assign clr   = (state == S_CLEAR);
    assign en    = (state == S_RUN);

    // ---- 3. the FSM ----
    always @(posedge clk) begin
        if (!rst_n) begin
            state <= S_IDLE;
            t     <= 0;
            done  <= 0;
            rsel  <= 0;
        end else begin
            if (cmd_read)
                rsel <= addr[$clog2(N*N):0];

            case (state)
                S_IDLE: if (cmd_compute) begin
                    t     <= 0;
                    done  <= 0;
                    state <= addr[0] ? S_CLEAR : S_RUN;  // addr[0] = clear flag
                end
                S_CLEAR: state <= S_RUN;
                S_RUN: if (t == LAST_T) begin
                    state <= S_IDLE;
                    done  <= 1;
                end else begin
                    t <= t + 1;
                end
                default: state <= S_IDLE;
            endcase
        end
    end

endmodule
