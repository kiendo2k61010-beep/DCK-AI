---
name: ic-physical-design
description: ASIC implementation from RTL to GDSII — logic synthesis, SDC timing constraints, floorplanning, power grid, placement, clock-tree synthesis, routing, static timing analysis (setup/hold, OCV, corners), IR drop / EM, DRC / LVS / antenna signoff and tapeout, with OpenLane 2 / OpenROAD / Yosys / OpenSTA / Magic / KLayout / Netgen or Synopsys / Cadence tools. Use for "layout IC", "back-end", "physical design", "vi mạch", "timing violation", "setup/hold", "STA", "DRC", "LVS", "tapeout", "Tiny Tapeout", "chip layout", "GDS".
---

# IC physical design (RTL → GDSII)

## Flow and tools

| Step | Output | Open source | Commercial |
|---|---|---|---|
| Synthesis | Gate-level netlist | Yosys (+ ABC) | Synopsys DC / Fusion Compiler, Cadence Genus |
| Constraints | SDC | — | — |
| Floorplan, IO, macros, power grid | DEF | OpenROAD | ICC2, Innovus |
| Placement + optimization | Placed DEF | OpenROAD (RePlAce / DPL) | ICC2, Innovus |
| Clock tree synthesis | CTS DEF | TritonCTS | CCOpt, ICC2 CTS |
| Routing | Routed DEF | FastRoute + TritonRoute | ICC2, Innovus NanoRoute |
| Parasitic extraction + STA | SPEF, timing reports | OpenRCX + OpenSTA | StarRC + PrimeTime, Quantus + Tempus |
| Physical verification | DRC / LVS / antenna reports | Magic, KLayout, Netgen | Calibre, Pegasus, ICV |
| Integrated flow | GDS | **OpenLane 2** (SKY130 / GF180 / IHP) | vendor reference flows |

Start a new OpenLane 2 design from `templates/openlane_config.json` and `templates/constraints.sdc`; check variable names against the docs of the installed OpenLane version (`openlane --help`, readthedocs), since names change between releases.

```bash
openlane --dockerized config.json      # or: nix-shell / pip-installed openlane config.json
openlane --last-run --flow openinklayout config.json   # open the result in KLayout
```

## Before running the flow

- RTL is lint-clean and verified (see `verilog-rtl`), has no latches unless intended, and every clock and reset is known.
- Write the **SDC first**: every clock (`create_clock`, generated clocks), IO delays relative to the right clock, false paths / multicycle paths only with a written justification, `set_load` / `set_driving_cell` for the IOs. Missing constraints = unconstrained paths = silent failures on silicon.
- Choose target utilization (40–60 % to start), aspect ratio, IO placement, macro placement (memories along edges, pins facing the logic).

## Static timing analysis

- **Setup** (max delay) must pass at the slow corner (SS, low V, high or low T depending on temperature inversion); **hold** (min delay) at the fast corner (FF, high V). Check all corners × all modes.
- Always read reports **after CTS with propagated clocks** and after routing with extracted parasitics — pre-CTS ideal-clock timing is optimistic.
- Look at WNS (worst negative slack), TNS (total), number of violating endpoints, max transition / capacitance / fanout violations.

| Setup violation fixes (in order) | Hold violation fixes |
|---|---|
| Fix constraints first (wrong clock, missing false path) | Insert delay buffers on the data path (the flow's hold repair) |
| Upsize / swap to faster cells (LVT), buffer long nets | Never "fix" hold by slowing the clock — hold is frequency-independent |
| Restructure logic, pipeline, retime | Check clock skew: large skew between launch/capture flops causes hold issues |
| Improve placement (cluster critical logic, reduce wire length) | Check for missing `set_clock_uncertainty` margin |
| Useful skew in CTS; last resort: relax the clock period | |

## Power and reliability

- Power grid: straps on the top metals, rings, enough vias; check **static and dynamic IR drop** (target < 5–10 % of VDD) and **electromigration** on power and high-activity signal nets.
- Decap cells near high-switching logic; filler and tap cells as the PDK requires.
- Antenna: let the router insert diodes or jumpers; fix remaining violations before signoff.

## Signoff checklist (tapeout)

- [ ] STA clean at all corners and modes with extracted parasitics (setup, hold, transition, cap, fanout).
- [ ] **DRC** clean with the foundry/PDK deck (Magic and KLayout decks for open PDKs; run both if available).
- [ ] **LVS** clean: layout netlist matches the gate-level netlist (Netgen / Calibre). Common causes of mismatch: shorts between power nets, unconnected well taps, pins with the wrong label.
- [ ] Antenna clean; density / fill rules met (metal fill inserted).
- [ ] Gate-level simulation with SDF back-annotation of the critical tests (reset, clock gating, CDC paths).
- [ ] IR drop and EM within limits; ESD/IO cells per the pad ring rules.
- [ ] Final GDS: correct top cell name, layer map, no empty or black-box cells, seal ring if required, matches the shuttle/foundry submission rules.

For low-cost tapeouts look at current open shuttle programs (e.g. Tiny Tapeout, IHP open-source MPW runs) — check their current schedules and submission templates, as programs change.

## Debugging guide

| Symptom | Likely cause / fix |
|---|---|
| Placement fails or detailed routing never converges | Utilization / density too high, macro channels too narrow, too many pins on one side — enlarge the die or lower the target density |
| Thousands of hold violations after CTS | Clock not propagated, wrong clock definition, or huge skew from a badly placed clock gate |
| Timing OK in OpenLane, failing in signoff STA | Different corner / RC model / SDC between steps — use one SDC for PnR and signoff where possible |
| LVS: "nets don't match" around power | Missing power connections to macros, `VPWR/VGND` vs `vccd1/vssd1` naming, missing well taps |
| DRC only in Magic, not KLayout (or vice versa) | Decks differ; fix both, the foundry's deck is the reference |

Related skills: `verilog-rtl` (RTL + verification), `analog-ic-spice` (analog macros, post-layout simulation).
