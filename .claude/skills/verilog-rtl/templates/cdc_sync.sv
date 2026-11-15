// Multi-flop synchronizer for a single-bit LEVEL signal entering clk_dst.
// Do NOT use for multi-bit buses (use an async FIFO or req/ack handshake)
// and do NOT put combinational logic in front of d_async (register it in the source domain).
// FPGA: the ASYNC_REG attribute keeps the flops together; also add a false-path /
// max-delay constraint on the d_async input.
`default_nettype none

module cdc_sync #(
  parameter int   STAGES    = 2,       // >= 2; use 3 for very high clock rates / MTBF targets
  parameter logic RESET_VAL = 1'b0
) (
  input  logic clk_dst,
  input  logic rst_dst_n,               // async assert, already synchronized de-assert
  input  logic d_async,
  output logic q
);
  (* ASYNC_REG = "TRUE" *) logic [STAGES-1:0] sync_q;

  always_ff @(posedge clk_dst or negedge rst_dst_n) begin
    if (!rst_dst_n) sync_q <= {STAGES{RESET_VAL}};
    else            sync_q <= {sync_q[STAGES-2:0], d_async};
  end

  assign q = sync_q[STAGES-1];
endmodule

`default_nettype wire
