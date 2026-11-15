---
name: verilog-rtl
description: Digital IC and FPGA RTL design in Verilog / SystemVerilog — synthesizable modules, FSMs, FIFOs, valid/ready handshakes, clock-domain crossing, self-checking testbenches, lint (Verilator), simulation (Icarus) and quick synthesis checks (Yosys). Use when writing, reviewing or debugging RTL, building a testbench, chasing latches / X-propagation / width bugs, or when the user mentions "thiết kế số", "vi mạch số", "mạch logic", "FPGA", "Verilog", "SystemVerilog", "RTL".
---

# Verilog / SystemVerilog RTL design

Goal: RTL that is synthesizable, lint-clean, verified by a self-checking testbench, and easy for the next engineer to read.

## Workflow

1. **Spec first.** Write down ports (name, width, direction, clock domain), reset behaviour, latency/throughput, and corner cases before writing RTL. For anything bigger than one module, sketch the block diagram and every clock/reset domain.
2. **Write RTL** following the coding rules below. Start every file with `` `default_nettype none `` and end with `` `default_nettype wire ``.
3. **Lint**: `scripts/lint.sh <files...>` (Verilator `-Wall`, falls back to Icarus). Fix every warning or waive it with a comment explaining why.
4. **Self-checking testbench** (start from `templates/tb_template.sv`): directed tests for corner cases + constrained-random stimulus + a reference model / scoreboard. The test must print `PASS`/`FAIL` and exit non-zero on failure — never "look at the waveform to check".
5. **Simulate**: `scripts/sim.sh <tb_top> <files...>` → writes `build/wave.vcd` (open with GTKWave or Surfer).
6. **Synthesis sanity check**: `scripts/synth.sh <top> <files...>` (Yosys). Look for inferred latches, unexpected cell counts, removed logic (usually an unconnected output), multiple drivers.
7. Hand off: FPGA → vendor tool with timing constraints (XDC/SDC); ASIC → see the `ic-physical-design` skill.

If a tool is missing, tell the user how to install it (`apt install iverilog verilator yosys gtkwave`, or the OSS CAD Suite bundle) instead of skipping verification silently.

## Coding rules (synthesizable subset)

| Rule | Why |
|---|---|
| Sequential logic: `always_ff @(posedge clk)` with **non-blocking** `<=` only | Avoids sim/synth mismatch and race conditions |
| Combinational logic: `always_comb` with **blocking** `=`; assign a default to every output at the top | Prevents inferred latches |
| One clock edge per `always_ff`; never use a data signal as a clock | Clock tree / STA sanity |
| Pick one reset style per project (sync is the safer default for FPGA; async-assert/sync-deassert for ASIC) and reset every control register (valid bits, FSM state, counters). Datapath registers may skip reset | Deterministic start-up, smaller area |
| Size every literal (`8'd0`, `'0`, `'1`) and match widths explicitly; use `$clog2` for counters/addresses | Silent truncation is the #1 RTL bug |
| Mark arithmetic `logic signed` only when you mean it; never mix signed and unsigned in one expression | Mixed expressions become unsigned |
| `unique case` / `priority case` with a `default` branch; FSM state as `typedef enum logic [N:0]` | Readable, catches illegal states |
| No `initial` blocks, `#delays`, `$display` or `force` in synthesizable RTL (FPGA ROM init via `$readmemh` is the exception) | Not synthesizable / ignored |
| One module per file, file name = module name; parameters in `UPPER_CASE`, signals in `snake_case`, active-low suffix `_n`, registered suffix `_q`/next `_d` | Readability |
| Every signal crossing clock domains goes through a synchronizer (see CDC below) | Metastability |

## Common building blocks

### FSM (two-process style)

```systemverilog
typedef enum logic [1:0] {IDLE, LOAD, RUN, DONE} state_t;
state_t state_q, state_d;

always_ff @(posedge clk) begin
  if (!rst_n) state_q <= IDLE;
  else        state_q <= state_d;
end

always_comb begin
  state_d = state_q;        // default: hold
  busy    = 1'b0;           // default every output
  unique case (state_q)
    IDLE: if (start)      state_d = LOAD;
    LOAD: begin busy = 1; state_d = RUN; end
    RUN : begin busy = 1; if (cnt_done) state_d = DONE; end
    DONE:                 state_d = IDLE;
    default:              state_d = IDLE;
  endcase
end
```

### Valid / ready handshake rules

- A transfer happens on a clock edge where `valid && ready`.
- The source must not drop `valid` or change `data` until the transfer happens; `valid` must not depend combinationally on `ready` (avoid loops).
- For timing closure, break long `ready` paths with a skid buffer (2-entry FIFO).

### Clock-domain crossing (CDC)

- **Single-bit level signal**: 2-flop synchronizer (3 flops above ~1 GHz or for high MTBF), no logic between the flops. See `templates/cdc_sync.sv`.
- **Single-cycle pulse**: toggle in the source domain → synchronize the toggle → edge-detect in the destination (`templates/cdc_pulse.sv`).
- **Multi-bit bus**: never synchronize bits independently. Use an async FIFO with Gray-coded pointers, or a req/ack handshake with the data held stable.
- **Resets**: assert asynchronously, de-assert synchronously in each domain (reset synchronizer).
- FPGA: constrain the synchronizer (`ASYNC_REG` attribute + `set_max_delay -datapath_only` / `set_false_path`).

### Synchronous FIFO

A parameterized, tested-pattern FIFO is in `templates/sync_fifo.sv` (power-of-two depth, extra pointer bit for full/empty). Its self-checking testbench is in `templates/sync_fifo_tb.sv` — use the pair as the reference example of the workflow above.

## Testbench checklist

- Clock generator + reset sequence; wait a few cycles after reset before stimulus.
- Drive inputs on the **negedge** (or with a small delay) and sample outputs on the posedge to avoid races.
- Reference model in the testbench (SystemVerilog queue, associative array or a simple behavioural model) and a scoreboard that compares every output.
- Count errors; at the end print `PASS` or `FAIL (<n> errors)` and call `$fatal(1)` on failure so scripts/CI see a non-zero exit.
- Global timeout (`#(TIMEOUT) $fatal(1, "timeout")`).
- Cover the corners: reset in the middle of activity, back-to-back transfers, full/empty boundaries, max/min values, overflow, simultaneous events.
- Seeded randomization (`$urandom(seed)`), and print the seed so failures reproduce.
- Simple SVA assertions where the simulator supports them (Verilator supports immediate and many concurrent assertions; Icarus has limited SVA):

```systemverilog
// no write when full
assert property (@(posedge clk) disable iff (!rst_n) !(wr_en && full))
  else $error("write while full");
```

## Review checklist (use when reviewing someone's RTL)

- [ ] Any `always_comb` / `always @*` path that does not assign every output → latch.
- [ ] Blocking assignments in sequential blocks or non-blocking in combinational blocks.
- [ ] Width mismatches, unsized literals, implicit nets (missing `` `default_nettype none ``).
- [ ] Signed/unsigned mixing; shift of signed values (`>>>` vs `>>`).
- [ ] Control registers without reset; reset polarity consistent across modules.
- [ ] Multiple drivers of one signal; outputs left undriven.
- [ ] Combinational loops (especially via valid/ready).
- [ ] Unsynchronized clock-domain crossings; multi-bit CDC without FIFO/handshake.
- [ ] Off-by-one in counters, FIFO pointers, address decode.
- [ ] Testbench actually checks results (not just dumps waves) and fails loudly.

## Debugging guide

| Symptom | Likely cause |
|---|---|
| Output is `X` in simulation | Uninitialized register (missing reset), multiple drivers, or reading out-of-range array index |
| Sim passes, hardware fails | Sim/synth mismatch (blocking in `always_ff`, incomplete sensitivity list), missing timing constraints, CDC, uninitialized FPGA register assumption |
| Synthesis removed most of the design | Outputs not connected to top-level ports, or a constant enable |
| Yosys/Vivado reports latch | Incomplete assignment in combinational block |
| Timing failure on a long path | Pipeline the path, retime, reduce logic depth, or check for a missing multicycle/false-path constraint |

## Scripts

| Script | What it does |
|---|---|
| `scripts/lint.sh <files...>` | `verilator --lint-only -Wall` (or `iverilog -Wall` fallback) |
| `scripts/sim.sh <tb_top> <files...>` | Compile with Icarus (`-g2012`), run, write `build/wave.vcd`, exit non-zero on failure |
| `scripts/synth.sh <top> <files...>` | Yosys generic synthesis + `check -assert` + `stat` |

Related skills: `ic-physical-design` (RTL→GDS), `analog-ic-spice` (analog blocks), `embedded-firmware` (software on the soft/hard CPU).
