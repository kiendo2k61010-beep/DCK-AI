---
name: pcb-design
description: Printed circuit board design from schematic to fabrication and assembly — component selection, schematic review, stackup, power integrity and decoupling, grounding, high-speed / RF routing (controlled impedance, differential pairs, length matching), trace width / via current calculations, EMC/ESD, thermal, DFM/DFA, and fab outputs (Gerber X2, drill, BOM, pick-and-place, STEP) in KiCad, Altium, EasyEDA or OrCAD. Use for "thiết kế mạch in", "PCB", "layout mạch", "vẽ mạch", "đi dây", "trở kháng", "Gerber", "đặt mạch JLCPCB/PCBWay", "KiCad", "Altium", "review schematic".
---

# PCB design and fabrication

## Workflow

1. **Requirements**: function, interfaces and connectors, power budget (every rail: voltage, max current, ripple), board size / mounting holes / enclosure, environment, quantity and target cost, certifications (CE/FCC → EMC from day one).
2. **Architecture**: block diagram, power tree (input → regulators → loads, with currents), clock tree, which signals are high-speed / sensitive / noisy.
3. **Components**: in stock at the assembler, not EOL ("NRND" = avoid), second source for critical parts, footprints verified against the datasheet land pattern. Prefer basic/extended parts of the chosen assembler to save setup fees.
4. **Schematic** → run ERC → review with `references/review-checklist.md` (schematic section).
5. **Stackup** from the fab's standard offerings (ask for their impedance table), then compute trace geometries with `scripts/pcb_calc.py`.
6. **Placement** (80 % of layout quality): connectors and mechanical parts first, then power stages, then critical ICs, decoupling caps right at the pins, keep noisy and sensitive blocks apart.
7. **Routing**: critical nets first (clocks, high-speed pairs, switching-regulator loops, analog), then power, then the rest.
8. **DRC** with the fab's rules loaded (min track/space, drill, annular ring, solder mask sliver) → review with the layout section of the checklist.
9. **Outputs** (see below), verify Gerbers in an independent viewer, order, and keep a bring-up plan (test points, current-limited first power-on).

## Calculations — `scripts/pcb_calc.py`

```bash
python3 scripts/pcb_calc.py trace-width --current 3 --rise 10 --oz 1 --length 50   # IPC-2221
python3 scripts/pcb_calc.py microstrip --z0 50 --h 0.2 --er 4.3                    # solve width
python3 scripts/pcb_calc.py stripline  --z0 50 --b 0.4 --er 4.3
python3 scripts/pcb_calc.py diff --w 0.15 --s 0.15 --h 0.1                          # ~90-100 ohm pairs
python3 scripts/pcb_calc.py via --drill 0.3 --plating 25
python3 scripts/pcb_calc.py skew --skew-ps 10 --eeff 3.3                            # length-match budget
python3 scripts/pcb_calc.py selftest
```

Closed-form formulas are a few percent off; for production controlled-impedance boards use the fab's impedance calculator / field solver and order impedance control.

## Key design rules

**Stackup and grounding**
- 4-layer default for anything with an MCU + RF/USB/high-speed: `SIG / GND / PWR / SIG` (or `SIG / GND / GND / SIG` with power poured on signal layers). Two-layer boards: keep a mostly unbroken ground pour on the bottom.
- One continuous ground plane; do not split it under signals. Every signal needs a return path directly beneath it — routing across a plane gap or slot creates an antenna.
- When a signal changes reference layer, place a ground via (or stitching cap for power references) next to the signal via.

**Power integrity and decoupling**
- Each IC power pin: 100 nF (0402/0603) as close as possible, via straight into the planes; bulk 4.7–22 µF per rail per IC cluster. Follow the datasheet when it says more.
- Switching regulators: copy the datasheet layout. Keep the **hot loop** (input cap → switch → diode/low-side FET) as small as possible, feedback trace away from the inductor and SW node, SW copper area minimal.
- Check every rail's current and copper width (trace-width), and via count for high-current paths.

**High-speed and RF**
- Controlled impedance where rise times are fast relative to trace length (rule of thumb: trace length > 1/6 of the rise-time distance), USB (90 Ω diff), Ethernet (100 Ω), HDMI/LVDS/MIPI (100 Ω), RF (50 Ω), DDR (40–60 Ω SE).
- Differential pairs: same length, constant spacing, symmetric, minimal vias, no stubs; match intra-pair length within the interface's skew budget (`skew` subcommand).
- Keep 3W spacing between aggressive nets; guard sensitive traces with ground and via stitching.
- RF: 50 Ω coplanar waveguide with ground via fence, keep-out under antennas per the module datasheet, matching network footprint (π) near the antenna.

**EMC / ESD / protection**
- TVS diodes at every connector right at the entry point, then series resistance / common-mode chokes as needed.
- Reverse-polarity, over-current (PTC/eFuse) and inrush protection on power inputs.
- Short, wide return paths for connector shields; filter cables leaving the board.

**Thermal and mechanical**
- Thermal pads: via array into ground plane (tented or filled per assembler rules), copper pour for heat spreading; estimate junction temperature from θJA and power.
- Keep components 0.5–1 mm from the board edge (V-score/panelization), check enclosure clearances and connector overhang with a 3D STEP export.

**DFM / DFA**
- Use the fab's capabilities with margin (e.g. ≥ 0.15 mm track/space, ≥ 0.3 mm drill for standard pricing).
- Fiducials (3 per side for assembled boards), polarity and pin-1 marks on silkscreen, reference designators readable and not on pads.
- Test points for every power rail, ground, reset, programming/debug (SWD/JTAG/UART) and key signals.

## Fabrication outputs

| File | Notes |
|---|---|
| Gerber X2 (RS-274X) per layer + board outline | Include paste and silkscreen layers |
| Excellon drill (PTH / NPTH separately) | Verify drill units match Gerbers |
| BOM (CSV) | Reference, value, footprint, MPN, manufacturer, supplier P/N, DNP flags |
| Pick-and-place / CPL | Positions in mm, rotation, side; check rotation offsets in the assembler's preview |
| Fab drawing / README | Stackup, thickness, finish (ENIG for fine pitch), impedance requirements, color |
| STEP | Mechanical check |

KiCad command-line exports and checks: `references/kicad-cli.md`. Always open the generated Gerbers in a separate viewer (KiCad GerbView, the fab's online viewer) before ordering.

## Bring-up checklist

1. Visual inspection + continuity check of each rail to ground (no shorts) before power.
2. First power-on from a current-limited bench supply; measure every rail, then ripple with a short ground spring on the probe.
3. Clocks / oscillators, then reset and debug interface, then each peripheral (see the `embedded-firmware` skill).
4. Record every fix as a rework note and feed it into the next revision.

Related skills: `embedded-firmware` (MCU bring-up), `analog-ic-spice` (simulate analog front ends), `ic-physical-design` (chip-level).
