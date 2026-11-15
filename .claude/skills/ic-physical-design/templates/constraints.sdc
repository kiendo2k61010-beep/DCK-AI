# Single-clock SDC template. Units: ns, pF (follow the liberty files of your PDK).
# Replace clk / rst_n / numbers with your design's values.

set clk_port   clk
set clk_period 10.0          ;# 100 MHz

create_clock -name core_clk -period $clk_period [get_ports $clk_port]
set_clock_uncertainty 0.25 [get_clocks core_clk]   ;# jitter + margin (use smaller values post-CTS)
set_clock_transition  0.15 [get_clocks core_clk]   ;# pre-CTS only; remove once clocks are propagated

# Inputs other than the clock.
#   OpenSTA / OpenROAD / OpenLane:
set non_clk_inputs [all_inputs -no_clocks]
#   Synopsys / Cadence equivalent:
#   set non_clk_inputs [remove_from_collection [all_inputs] [get_ports $clk_port]]

# IO budget: assume 20 % of the period is used outside the chip on each side.
set io_delay [expr {0.2 * $clk_period}]
set_input_delay  $io_delay -clock core_clk $non_clk_inputs
set_output_delay $io_delay -clock core_clk [all_outputs]

# Electrical environment of the IOs (pick a real cell from your standard-cell library).
set_driving_cell -lib_cell sky130_fd_sc_hd__inv_2 -pin Y $non_clk_inputs
set_load 0.033 [all_outputs]

# Design rules (match or tighten the liberty defaults).
set_max_transition 1.5 [current_design]
set_max_fanout     16  [current_design]

# Asynchronous reset input: not timed as data; it must still be synchronized on chip
# (async assert, sync de-assert). Remove this line if your reset is synchronous.
set_false_path -from [get_ports rst_n]

# Every false path / multicycle path below needs a comment explaining why it is safe.
# set_multicycle_path 2 -setup -from [get_cells u_slow/*] -to [get_cells u_slow_dst/*]
# set_multicycle_path 1 -hold  -from [get_cells u_slow/*] -to [get_cells u_slow_dst/*]
