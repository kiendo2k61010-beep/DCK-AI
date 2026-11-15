// Self-checking testbench skeleton. Replace every TODO.
// Run:  scripts/sim.sh <module>_tb <rtl files...> <this file> +seed=123
`timescale 1ns/1ps
`default_nettype none

module my_module_tb;                       // TODO: rename to <dut>_tb
  localparam int CLK_PERIOD = 10;          // ns
  localparam int N_RANDOM   = 1000;
  localparam int TIMEOUT    = 1_000_000;   // ns

  logic clk = 1'b0;
  logic rst_n = 1'b0;
  // TODO: declare DUT inputs (initialised) and outputs
  // logic [7:0] in_data = '0;
  // logic [7:0] out_data;

  // TODO: instantiate the DUT with explicit named connections
  // my_module #(.WIDTH(8)) dut (.clk(clk), .rst_n(rst_n), .in_data(in_data), .out_data(out_data));

  always #(CLK_PERIOD/2) clk = ~clk;

  int errors = 0;
  int seed   = 1;

  // Compare one observed value against the reference model.
  task automatic check(input logic [63:0] got, input logic [63:0] exp, input string what);
    if (got !== exp) begin
      errors++;
      $display("ERROR t=%0t %s: got %h expected %h", $time, what, got, exp);
    end
  endtask

  // TODO: reference model -- a function, a queue, or an associative array
  // function automatic logic [7:0] model(input logic [7:0] x); return x + 1; endfunction

  task automatic reset_dut();
    rst_n = 1'b0;
    repeat (3) @(posedge clk);
    @(negedge clk) rst_n = 1'b1;
  endtask

  initial begin
    if (!$value$plusargs("seed=%d", seed)) seed = 1;
    $display("seed=%0d", seed);
    $dumpfile("build/wave.vcd");
    $dumpvars(0, my_module_tb);           // TODO: match module name

    reset_dut();

    // 1) directed corner cases: min/max values, back-to-back, reset mid-operation ...
    // @(negedge clk) in_data = 8'h00; @(posedge clk); #1 check(out_data, model(8'h00), "min");

    // 2) seeded random stimulus checked against the model
    for (int i = 0; i < N_RANDOM; i++) begin
      @(negedge clk);
      // in_data = $random(seed);
      // @(posedge clk); #1 check(out_data, model(in_data), "random");
    end

    if (errors == 0) $display("PASS (seed=%0d)", seed);
    else             $fatal(1, "FAIL: %0d errors (seed=%0d)", errors, seed);
    $finish;
  end

  initial begin
    #(TIMEOUT);
    $fatal(1, "TIMEOUT after %0d ns", TIMEOUT);
  end
endmodule

`default_nettype wire
