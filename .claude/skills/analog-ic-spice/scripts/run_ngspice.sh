#!/usr/bin/env bash
# Run an ngspice netlist in batch mode (its .control block does the analyses).
#   Usage: run_ngspice.sh <netlist.cir>
# Log goes to build/<name>.log; exits non-zero if ngspice reports an error.
set -euo pipefail

[ $# -eq 1 ] || { echo "usage: $0 <netlist.cir>" >&2; exit 2; }
net=$1
command -v ngspice >/dev/null || { echo "ngspice not found: apt install ngspice (or the OSS CAD Suite / IIC-OSIC-TOOLS container)" >&2; exit 127; }

mkdir -p build
log="build/$(basename "${net%.*}").log"
ngspice -b "$net" 2>&1 | tee "$log"

if grep -Eiq '^(error|.*fatal)|singular matrix|timestep too small|no such vector' "$log"; then
  echo "ngspice reported a problem -- see $log" >&2
  exit 1
fi
echo "done (log: $log)"
