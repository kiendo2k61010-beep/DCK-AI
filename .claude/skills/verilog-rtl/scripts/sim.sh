#!/usr/bin/env bash
# Compile and run a SystemVerilog testbench.
#   Usage: sim.sh <tb_top_module> <file.sv>... [+plusarg ...]
#   SIM=verilator sim.sh ...   # use Verilator 5 (--binary --timing) instead of Icarus
# Writes build/sim.log (and build/wave.vcd if the testbench dumps it).
# Exits non-zero if compilation fails or the log contains FAIL / ERROR / TIMEOUT / FATAL.
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "usage: $0 <tb_top_module> <files...> [+plusarg ...]" >&2
  exit 2
fi

top=$1; shift
files=(); plusargs=()
for a in "$@"; do
  case "$a" in
    +*) plusargs+=("$a") ;;
    *)  files+=("$a") ;;
  esac
done

mkdir -p build
log=build/sim.log
sim=${SIM:-iverilog}

case "$sim" in
  iverilog)
    command -v iverilog >/dev/null || { echo "iverilog not found: install with 'apt install iverilog' or the OSS CAD Suite" >&2; exit 127; }
    iverilog -g2012 -Wall -o build/sim.vvp -s "$top" "${files[@]}"
    vvp -n build/sim.vvp ${plusargs[@]+"${plusargs[@]}"} | tee "$log"
    ;;
  verilator)
    command -v verilator >/dev/null || { echo "verilator not found: install with 'apt install verilator' (v5+ needed for --timing)" >&2; exit 127; }
    verilator --binary --timing --trace -Wno-fatal -j 0 --top-module "$top" -Mdir build/obj_dir "${files[@]}"
    "build/obj_dir/V$top" ${plusargs[@]+"${plusargs[@]}"} | tee "$log"
    ;;
  *)
    echo "unknown SIM=$sim (use iverilog or verilator)" >&2
    exit 2
    ;;
esac

if grep -Eq '(^|[^A-Za-z])(FAIL|ERROR|TIMEOUT|FATAL)' "$log"; then
  echo "simulation FAILED -- see $log" >&2
  exit 1
fi
echo "simulation passed (log: $log; waveform if dumped: build/wave.vcd)"
