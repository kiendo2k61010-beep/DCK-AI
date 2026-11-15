// Self-checking testbench for sync_fifo: boundary test (fill/overfill/drain/overdrain)
// followed by seeded random traffic, checked against a queue reference model.
// Run:  scripts/sim.sh sync_fifo_tb templates/sync_fifo.sv templates/sync_fifo_tb.sv +seed=42
`timescale 1ns/1ps
`default_nettype none

module sync_fifo_tb;
  localparam int WIDTH = 8;
  localparam int DEPTH = 8;
  localparam int N_OPS = 2000;

  logic                   clk = 1'b0;
  logic                   rst_n = 1'b0;
  logic                   wr_en = 1'b0;
  logic                   rd_en = 1'b0;
  logic [WIDTH-1:0]       wr_data = '0;
  logic [WIDTH-1:0]       rd_data;
  logic                   full, empty;
  logic [$clog2(DEPTH):0] count;

  sync_fifo #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (
    .clk(clk), .rst_n(rst_n),
    .wr_en(wr_en), .wr_data(wr_data),
    .rd_en(rd_en), .rd_data(rd_data),
    .full(full), .empty(empty), .count(count)
  );

  always #5 clk = ~clk;

  // ---------------- reference model + scoreboard ----------------
  logic [WIDTH-1:0] model [$];
  logic [WIDTH-1:0] expected;
  bit               check_pending = 0;
  int               errors = 0;
  int               seed = 1;

  // At the posedge the TB sees pre-edge values (DUT updates in the NBA region),
  // i.e. exactly the values the DUT uses to decide what happens on this edge.
  always @(posedge clk) begin
    if (rst_n) begin
      // 1) read data latched on the previous edge
      if (check_pending && rd_data !== expected) begin
        errors++;
        $display("ERROR t=%0t: rd_data=%h expected=%h", $time, rd_data, expected);
      end
      // 2) flags agree with the model
      if (count !== model.size() || empty !== (model.size() == 0) || full !== (model.size() == DEPTH)) begin
        errors++;
        $display("ERROR t=%0t: count=%0d empty=%b full=%b, model size=%0d",
                 $time, count, empty, full, model.size());
      end
      // 3) apply this edge's operations to the model
      check_pending = 0;
      if (rd_en && !empty) begin
        expected      = model.pop_front();
        check_pending = 1;
      end
      if (wr_en && !full) model.push_back(wr_data);
    end
  end

  // ---------------- stimulus (driven on negedge) ----------------
  initial begin
    if (!$value$plusargs("seed=%d", seed)) seed = 1;
    $display("sync_fifo_tb: seed=%0d", seed);
    $dumpfile("build/wave.vcd");
    $dumpvars(0, sync_fifo_tb);

    repeat (3) @(posedge clk);
    @(negedge clk) rst_n = 1'b1;

    // boundary: write DEPTH+2 times (last two must be dropped), then read DEPTH+2 times
    for (int i = 0; i < DEPTH + 2; i++) begin
      @(negedge clk); wr_en = 1'b1; rd_en = 1'b0; wr_data = i[WIDTH-1:0];
    end
    for (int i = 0; i < DEPTH + 2; i++) begin
      @(negedge clk); wr_en = 1'b0; rd_en = 1'b1;
    end

    // random traffic
    for (int i = 0; i < N_OPS; i++) begin
      @(negedge clk);
      wr_en   = ($unsigned($random(seed)) % 100) < 55;
      rd_en   = ($unsigned($random(seed)) % 100) < 45;
      wr_data = $random(seed);
    end

    @(negedge clk); wr_en = 1'b0; rd_en = 1'b0;
    repeat (5) @(posedge clk);

    if (errors == 0) $display("PASS: %0d random ops, seed=%0d", N_OPS, seed);
    else             $fatal(1, "FAIL: %0d errors, seed=%0d", errors, seed);
    $finish;
  end

  initial begin
    #1_000_000;
    $fatal(1, "TIMEOUT");
  end
endmodule

`default_nettype wire
