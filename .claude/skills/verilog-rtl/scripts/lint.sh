#!/usr/bin/env bash
# Lint Verilog / SystemVerilog. Prefers Verilator -Wall, falls back to Icarus -Wall.
#   Usage: lint.sh [--top <module>] <files...>
set -euo pipefail

top_args=()
if [ "${1:-}" = "--top" ]; then
  top_args=(--top-module "$2")
  shift 2
fi
[ $# -ge 1 ] || { echo "usage: $0 [--top <module>] <files...>" >&2; exit 2; }

if command -v verilator >/dev/null; then
  extra=()
  # Verilator 5 needs --timing to accept testbench delays; v4 does not know the flag.
  if verilator --version | grep -Eq 'Verilator ([5-9]|[1-9][0-9])\.'; then extra+=(--timing); fi
  verilator --lint-only -Wall ${extra[@]+"${extra[@]}"} ${top_args[@]+"${top_args[@]}"} "$@"
  echo "verilator lint: clean"
elif command -v iverilog >/dev/null; then
  echo "verilator not found -- using iverilog -Wall (weaker checks)" >&2
  iverilog -g2012 -Wall -o /dev/null "$@"
  echo "iverilog: compiled without errors (review any warnings above)"
else
  echo "neither verilator nor iverilog found: apt install verilator iverilog (or the OSS CAD Suite)" >&2
  exit 127
fi
