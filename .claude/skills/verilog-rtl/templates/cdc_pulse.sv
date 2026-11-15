// Single-cycle pulse crossing from clk_src to clk_dst (toggle synchronizer).
// Constraint: source pulses must be at least ~3 destination clock periods apart,
// otherwise pulses are lost. For bursts use an async FIFO instead.
`default_nettype none

module cdc_pulse (
  input  logic clk_src,
  input  logic rst_src_n,
  input  logic pulse_src,
  input  logic clk_dst,
  input  logic rst_dst_n,
  output logic pulse_dst
);
  logic toggle_src_q;
  logic toggle_dst;
  logic toggle_dst_q;

  always_ff @(posedge clk_src or negedge rst_src_n) begin
    if (!rst_src_n)     toggle_src_q <= 1'b0;
    else if (pulse_src) toggle_src_q <= ~toggle_src_q;
  end

  cdc_sync #(.STAGES(2)) u_sync (
    .clk_dst(clk_dst), .rst_dst_n(rst_dst_n),
    .d_async(toggle_src_q), .q(toggle_dst)
  );

  always_ff @(posedge clk_dst or negedge rst_dst_n) begin
    if (!rst_dst_n) toggle_dst_q <= 1'b0;
    else            toggle_dst_q <= toggle_dst;
  end

  assign pulse_dst = toggle_dst ^ toggle_dst_q;
endmodule

`default_nettype wire
