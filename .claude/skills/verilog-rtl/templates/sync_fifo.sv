// Synchronous FIFO, power-of-two depth, registered read data (1-cycle read latency).
// Full/empty use one extra pointer bit: equal pointers => empty,
// equal low bits with different MSB => full.
`default_nettype none

module sync_fifo #(
  parameter int WIDTH = 8,
  parameter int DEPTH = 16            // must be a power of two, >= 2
) (
  input  logic                    clk,
  input  logic                    rst_n,    // synchronous, active-low
  input  logic                    wr_en,
  input  logic [WIDTH-1:0]        wr_data,
  input  logic                    rd_en,
  output logic [WIDTH-1:0]        rd_data,  // valid the cycle after an accepted read
  output logic                    full,
  output logic                    empty,
  output logic [$clog2(DEPTH):0]  count
);
  localparam int AW = $clog2(DEPTH);

  logic [WIDTH-1:0] mem [DEPTH];
  logic [AW:0]      wr_ptr_q, rd_ptr_q;
  logic             do_wr, do_rd;

  assign do_wr = wr_en && !full;    // writes while full are dropped
  assign do_rd = rd_en && !empty;   // reads while empty are ignored

  always_ff @(posedge clk) begin
    if (!rst_n) begin
      wr_ptr_q <= '0;
      rd_ptr_q <= '0;
    end else begin
      if (do_wr) wr_ptr_q <= wr_ptr_q + 1'b1;
      if (do_rd) rd_ptr_q <= rd_ptr_q + 1'b1;
    end
  end

  // Storage and read register are not reset (datapath) -> infers block/distributed RAM.
  always_ff @(posedge clk) begin
    if (do_wr) mem[wr_ptr_q[AW-1:0]] <= wr_data;
    if (do_rd) rd_data <= mem[rd_ptr_q[AW-1:0]];
  end

  assign count = wr_ptr_q - rd_ptr_q;
  assign empty = (wr_ptr_q == rd_ptr_q);
  assign full  = (wr_ptr_q[AW] != rd_ptr_q[AW]) &&
                 (wr_ptr_q[AW-1:0] == rd_ptr_q[AW-1:0]);

  // synthesis translate_off
  initial begin
    if (DEPTH < 2 || (DEPTH & (DEPTH - 1)) != 0)
      $fatal(1, "sync_fifo: DEPTH (%0d) must be a power of two >= 2", DEPTH);
  end
  // synthesis translate_on

endmodule

`default_nettype wire
