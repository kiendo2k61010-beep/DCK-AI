# PCB design review checklist

Go through every item; record "N/A" rather than skipping silently.

## Schematic

- [ ] Every IC: all power pins connected, decoupling per datasheet, exposed pad connected as required.
- [ ] Unused inputs tied (not floating); unused outputs left open; open-drain lines have pull-ups (I2C: 2.2–10 kΩ depending on speed and bus capacitance).
- [ ] Reset, boot-mode and enable pins have defined default states (pull-ups/downs) and are accessible on test points.
- [ ] Voltage levels match between every pair of connected devices (3.3 V vs 1.8 V vs 5 V tolerant); level shifters where needed.
- [ ] Absolute maximum ratings respected at power-up and power-down (sequencing, back-powering through IO pins).
- [ ] Regulators: input/output caps (value, voltage rating with DC-bias derating, ESR for stability), feedback divider values, inductor saturation current, thermal dissipation.
- [ ] Connectors: pinout checked against the mating cable/board, ESD protection at every external pin, polarity protection on power inputs.
- [ ] Crystal: load capacitors computed from C_L and stray capacitance (C = 2·(C_L − C_stray)), correct drive level.
- [ ] Programming/debug header (SWD/JTAG/UART) present and matches the probe's pinout.
- [ ] LEDs have current-limiting resistors; switches have debounce where firmware cannot handle it.
- [ ] Net names on all important nets; no single-pin nets; ERC clean (or every waiver justified).
- [ ] BOM: every part in stock, footprint matches the exact package suffix of the MPN, voltage/power ratings with margin (caps ≥ 1.5–2× working voltage, resistors ≤ 50 % rated power).

## Layout

- [ ] Board outline, mounting holes, keep-outs and connector positions match the mechanical drawing / enclosure.
- [ ] Decoupling caps placed at the pins they serve, with short low-inductance connections to the planes.
- [ ] Switching regulator hot loops minimal; feedback trace routed from the load point and away from the SW node.
- [ ] Ground plane continuous under all high-speed and sensitive signals; no traces crossing plane splits.
- [ ] Controlled-impedance nets use the computed width/spacing on the intended layer; differential pairs length-matched and coupled.
- [ ] Return-path vias next to signal vias that change reference planes.
- [ ] Crystal close to the MCU, guarded by ground, no signals routed underneath.
- [ ] Analog section separated from digital/switching noise; analog ground strategy deliberate.
- [ ] Trace widths and via counts sufficient for every current path (pcb_calc trace-width / via).
- [ ] Antenna keep-outs per the RF module datasheet (no copper, components or ground pour in the zone).
- [ ] Thermal: exposed pads with via arrays, copper area for heat spreading, hot parts away from sensitive ones.
- [ ] Test points for rails, ground, debug and key signals; probe-able with the board in its enclosure if needed.
- [ ] Silkscreen: reference designators, pin 1 / polarity marks, board name + revision + date, no silk on pads.
- [ ] Fiducials and tooling holes for assembly; components ≥ 0.5 mm from board edges (more with V-score).
- [ ] DRC clean with the fab's rule set; no unrouted nets; zones refilled before export.

## Outputs

- [ ] Gerbers + drill re-imported and inspected in an independent viewer (all layers, outline, drill alignment).
- [ ] Pick-and-place rotations and polarities checked in the assembler's preview.
- [ ] BOM and CPL reference designators match one-to-one; DNP parts excluded from both.
- [ ] Fab notes: thickness, copper weights, finish, solder mask color, impedance control requests, panelization.
- [ ] Revision tagged in version control together with the exported outputs.
