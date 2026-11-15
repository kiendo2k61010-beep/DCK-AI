# KiCad command-line (kicad-cli) cheat sheet

Available in KiCad 7+; options differ between versions, so confirm with
`kicad-cli <command> --help` before scripting. Paths below assume
`board.kicad_sch` / `board.kicad_pcb` in the current directory.

## Checks

```bash
kicad-cli sch erc --output out/erc.rpt --severity-error --exit-code-violations board.kicad_sch
kicad-cli pcb drc --output out/drc.rpt --severity-error --exit-code-violations board.kicad_pcb
# --format json for machine-readable reports; --schematic-parity (KiCad 8+) also checks PCB vs schematic
```

With `--exit-code-violations` the command exits non-zero on violations, which makes it usable in CI.

## Fabrication outputs

```bash
mkdir -p out/gerbers
kicad-cli pcb export gerbers --output out/gerbers/ \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
  board.kicad_pcb
kicad-cli pcb export drill --output out/gerbers/ --format excellon --excellon-separate-th \
  --generate-map --map-format gerberx2 board.kicad_pcb
kicad-cli pcb export pos --output out/cpl.csv --format csv --units mm --side both board.kicad_pcb
kicad-cli sch export bom --output out/bom.csv board.kicad_sch     # KiCad 8+: --fields / --group-by
kicad-cli sch export pdf --output out/schematic.pdf board.kicad_sch
kicad-cli pcb export step --output out/board.step board.kicad_pcb
```

For a 2-layer board drop the `In1.Cu,In2.Cu` layers. Newer KiCad versions can also take
the board's saved plot settings (`--board-plot-params`), which keeps CLI output identical
to the GUI plot dialog.

## Assembler notes

- JLCPCB / PCBWay accept the Gerber zip + BOM + CPL above; column names differ — rename
  headers (e.g. `Designator, Val, Package, Mid X, Mid Y, Rotation, Layer`) to the
  assembler's template.
- Rotation offsets: footprints whose library zero orientation differs from the
  assembler's need per-part rotation corrections — always check the 3D/placement preview.

## CI idea

Run ERC + DRC + exports on every commit (e.g. a GitHub Actions job using the official
`kicad/kicad` container image) and attach `out/` as a build artifact.
