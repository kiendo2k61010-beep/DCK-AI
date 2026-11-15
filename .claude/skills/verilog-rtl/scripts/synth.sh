#!/usr/bin/env bash
# Generic Yosys synthesis as an RTL sanity check: fails on latches, multiple drivers,
# undriven signals and combinational loops, then prints cell statistics.
#   Usage: synth.sh <top_module> <files...>
# Heavy SystemVerilog (packages, interfaces): convert with sv2v first or use yosys-slang.
set -euo pipefail

[ $# -ge 2 ] || { echo "usage: $0 <top_module> <files...>" >&2; exit 2; }
top=$1; shift
command -v yosys >/dev/null || { echo "yosys not found: apt install yosys (or the OSS CAD Suite)" >&2; exit 127; }

mkdir -p build
script=build/synth.ys
{
  echo "read_verilog -sv $*"
  echo "hierarchy -check -top $top"
  echo "proc"
  echo "check -assert"
  echo "synth -top $top"
  echo 'select -assert-none t:$_DLATCH*'   # any latch => error
  echo "check -assert"
  echo "tee -o build/${top}_stat.txt stat"
  echo "write_json build/${top}.json"
} > "$script"

if yosys -l build/synth.log -s "$script" > /dev/null; then
  cat "build/${top}_stat.txt"
  echo "synthesis OK (full log: build/synth.log)"
else
  grep -E 'ERROR|Latch inferred|Assertion failed|Warning' build/synth.log | tail -20 >&2 || true
  echo "synthesis check FAILED -- see build/synth.log" >&2
  exit 1
fi
