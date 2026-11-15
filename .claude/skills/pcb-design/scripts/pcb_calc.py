#!/usr/bin/env python3
"""PCB engineering calculator (no dependencies).

Subcommands
  trace-width  IPC-2221 trace width for a current and temperature rise
  microstrip   Single-ended microstrip Z0 / eps_eff / delay (Hammerstad-Jensen, with copper thickness)
  stripline    Symmetric stripline Z0 (Cohn exact for t=0, plus IPC-2141 with thickness)
  diff         Edge-coupled differential impedance (IPC-2141 approximations)
  via          Via barrel resistance and approximate current capacity
  skew         Allowed length mismatch for a timing-skew budget
  selftest     Check the formulas against known reference values

All lengths in mm unless stated. Closed-form results are typically within a few
percent; confirm controlled-impedance stackups with the fab's field solver.
Solder mask lowers outer-layer microstrip Z0 by roughly 1-3 ohm.
"""
from __future__ import annotations

import argparse
import math
import sys

ETA0 = 376.730313668        # free-space impedance [ohm]
C0_MM_PER_PS = 0.299792458  # speed of light [mm/ps]
MIL_PER_MM = 1000 / 25.4
OZ_TO_MM = 0.0347            # 1 oz/ft^2 copper ~ 34.7 um (1.37 mil)
RHO_CU = 1.72e-8             # ohm*m at 20 C


# ---------------------------------------------------------------- IPC-2221
def ipc2221_area_mil2(current_a: float, rise_c: float, internal: bool) -> float:
    k = 0.024 if internal else 0.048
    return (current_a / (k * rise_c ** 0.44)) ** (1 / 0.725)


def ipc2221_current(area_mil2: float, rise_c: float, internal: bool) -> float:
    k = 0.024 if internal else 0.048
    return k * rise_c ** 0.44 * area_mil2 ** 0.725


def trace_width_mm(current_a: float, rise_c: float, copper_oz: float, internal: bool) -> float:
    area = ipc2221_area_mil2(current_a, rise_c, internal)
    thickness_mil = copper_oz * OZ_TO_MM * MIL_PER_MM
    return area / thickness_mil / MIL_PER_MM


# ---------------------------------------------------------------- microstrip
def _z01(u: float) -> float:
    """Hammerstad-Jensen impedance of a zero-thickness strip in air."""
    f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
    return ETA0 / (2 * math.pi) * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))


def _eeff0(u: float, er: float) -> float:
    a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    return (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)


def microstrip(w: float, h: float, er: float, t: float = 0.0) -> tuple[float, float]:
    """Return (Z0 [ohm], eps_eff) of a microstrip of width w over height h (static, no dispersion)."""
    u = w / h
    if t <= 0:
        e = _eeff0(u, er)
        return _z01(u) / math.sqrt(e), e
    tn = t / h
    coth2 = 1 / math.tanh(math.sqrt(6.517 * u)) ** 2
    du1 = tn / math.pi * math.log(1 + 4 * math.e / (tn * coth2))
    dur = 0.5 * (1 + 1 / math.cosh(math.sqrt(er - 1))) * du1
    u1, ur = u + du1, u + dur
    e_r = _eeff0(ur, er)
    z0 = _z01(ur) / math.sqrt(e_r)
    eeff = e_r * (_z01(u1) / _z01(ur)) ** 2
    return z0, eeff


def solve_width(target_z0: float, fn, lo: float = 1e-3, hi: float = 20.0) -> float:
    """Bisection on width (Z0 decreases monotonically with width)."""
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        if fn(mid) > target_z0:
            lo = mid
        else:
            hi = mid
    return math.sqrt(lo * hi)


# ---------------------------------------------------------------- stripline
def _ellip_k(k: float) -> float:
    """Complete elliptic integral of the first kind via the arithmetic-geometric mean."""
    a, b = 1.0, math.sqrt(1 - k * k)
    for _ in range(60):
        a, b = (a + b) / 2, math.sqrt(a * b)
    return math.pi / (2 * a)


def stripline_cohn(w: float, b: float, er: float) -> float:
    """Exact Z0 of a zero-thickness strip centred between planes spaced b."""
    x = math.pi * w / (2 * b)
    k = 1 / math.cosh(x)
    kp = math.tanh(x)
    return ETA0 / (4 * math.sqrt(er)) * _ellip_k(k) / _ellip_k(kp)


def stripline_ipc(w: float, b: float, er: float, t: float) -> float:
    """IPC-2141 approximation; valid for w/b < 0.35 and t/b < 0.25."""
    return 60 / math.sqrt(er) * math.log(1.9 * b / (0.8 * w + t))


# ---------------------------------------------------------------- helpers
def delay_ps_per_mm(eeff: float) -> float:
    return math.sqrt(eeff) / C0_MM_PER_PS


def via(drill_mm: float, plating_um: float, length_mm: float, rise_c: float) -> dict[str, float]:
    r_out = drill_mm / 2
    r_in = r_out - plating_um / 1000
    if r_in <= 0:
        raise ValueError("plating thicker than the hole radius")
    area_mm2 = math.pi * (r_out ** 2 - r_in ** 2)
    res = RHO_CU * (length_mm / 1000) / (area_mm2 * 1e-6)
    amps = ipc2221_current(area_mm2 * MIL_PER_MM ** 2, rise_c, internal=False)
    return {"area_mm2": area_mm2, "resistance_mohm": res * 1000, "current_A": amps}


# ---------------------------------------------------------------- CLI
def cmd_trace_width(a) -> None:
    w = trace_width_mm(a.current, a.rise, a.oz, a.internal)
    layer = "internal" if a.internal else "external"
    print(f"IPC-2221 {layer}, {a.oz:g} oz, {a.current:g} A, dT={a.rise:g} C -> width >= {w:.3f} mm ({w * MIL_PER_MM:.1f} mil)")
    if a.length:
        r = RHO_CU * (a.length / 1000) / (w * a.oz * OZ_TO_MM * 1e-6)
        print(f"  resistance over {a.length:g} mm: {r * 1000:.1f} mOhm, drop {r * a.current * 1000:.1f} mV, loss {r * a.current ** 2 * 1000:.1f} mW")
    print("  note: IPC-2221 is conservative for wide traces; IPC-2152 / thermal simulation for high currents.")


def cmd_microstrip(a) -> None:
    if a.z0:
        w = solve_width(a.z0, lambda x: microstrip(x, a.h, a.er, a.t)[0])
        z0, e = microstrip(w, a.h, a.er, a.t)
        print(f"width for {a.z0:g} ohm: w = {w:.4f} mm ({w * MIL_PER_MM:.2f} mil)")
    else:
        z0, e = microstrip(a.w, a.h, a.er, a.t)
    print(f"microstrip: Z0 = {z0:.2f} ohm, eps_eff = {e:.3f}, delay = {delay_ps_per_mm(e):.2f} ps/mm")


def cmd_stripline(a) -> None:
    def z_of(w: float) -> float:
        return stripline_cohn(w, a.b, a.er)
    if a.z0:
        w = solve_width(a.z0, z_of)
        print(f"width for {a.z0:g} ohm (t=0, exact): w = {w:.4f} mm ({w * MIL_PER_MM:.2f} mil)")
    else:
        w = a.w
    print(f"stripline (b = {a.b:g} mm plane-to-plane): Z0(t=0, Cohn exact) = {z_of(w):.2f} ohm")
    if a.t > 0 and w / a.b < 0.35 and a.t / a.b < 0.25:
        print(f"  IPC-2141 with t = {a.t:g} mm: Z0 = {stripline_ipc(w, a.b, a.er, a.t):.2f} ohm")
    print(f"  delay = {delay_ps_per_mm(a.er):.2f} ps/mm (eps_eff = eps_r)")


def cmd_diff(a) -> None:
    if a.kind == "microstrip":
        z0, e = microstrip(a.w, a.h, a.er, a.t)
        zd = 2 * z0 * (1 - 0.48 * math.exp(-0.96 * a.s / a.h))
    else:
        z0, e = stripline_cohn(a.w, a.h, a.er), a.er
        zd = 2 * z0 * (1 - 0.347 * math.exp(-2.9 * a.s / a.h))
    print(f"edge-coupled {a.kind}: Z0(single) = {z0:.2f} ohm, Zdiff ~ {zd:.1f} ohm (IPC-2141 approx., +/-10 %)")
    print(f"  delay = {delay_ps_per_mm(e):.2f} ps/mm; keep the pair spacing constant and match P/N lengths")


def cmd_via(a) -> None:
    r = via(a.drill, a.plating, a.length, a.rise)
    print(f"via d={a.drill:g} mm, plating {a.plating:g} um, length {a.length:g} mm:")
    print(f"  barrel copper {r['area_mm2']:.4f} mm^2, R = {r['resistance_mohm']:.2f} mOhm, ~{r['current_A']:.2f} A for dT={a.rise:g} C")
    print("  use several vias in parallel for power; thermal relief on planes reduces capacity")


def cmd_skew(a) -> None:
    dpm = delay_ps_per_mm(a.eeff)
    print(f"eps_eff {a.eeff:g}: {dpm:.2f} ps/mm -> {a.skew_ps:g} ps skew budget = {a.skew_ps / dpm:.2f} mm length mismatch")


def selftest() -> int:
    checks = []

    def check(name: str, got: float, exp: float, tol: float) -> None:
        ok = abs(got - exp) / abs(exp) <= tol
        checks.append(ok)
        print(f"  [{'ok' if ok else 'FAIL'}] {name}: {got:.4g} (expected ~{exp:.4g}, tol {tol:.0%})")

    print("pcb_calc selftest")
    # 1 A, 10 C, 1 oz external -> ~0.30 mm (common calculators: 11.8 mil)
    check("IPC-2221 width 1A/10C/1oz ext [mm]", trace_width_mm(1, 10, 1, False), 0.30, 0.03)
    # internal layers need ~2.6x the area for the same current
    check("IPC-2221 internal/external width ratio", trace_width_mm(1, 10, 1, True) / trace_width_mm(1, 10, 1, False), 2 ** (1 / 0.725), 0.001)
    # textbook: 50 ohm microstrip on alumina (er 9.8) needs w/h ~ 0.95
    check("microstrip er=9.8 w/h=0.95 Z0 [ohm]", microstrip(0.95, 1.0, 9.8)[0], 50.0, 0.02)
    # quasi-static eps_eff on FR-4 at w/h ~ 2 is ~3.3-3.4
    check("microstrip er=4.3 w/h=2 eps_eff", microstrip(2.0, 1.0, 4.3)[1], 3.33, 0.03)
    # copper thickness lowers Z0
    checks.append(microstrip(0.3, 0.2, 4.3, 0.035)[0] < microstrip(0.3, 0.2, 4.3, 0.0)[0])
    print(f"  [{'ok' if checks[-1] else 'FAIL'}] thickness correction lowers Z0")
    # Pozar wide-strip approximation: Z0 = 30*pi/sqrt(er) / (w/b + 0.441) for w/b > 0.35, t = 0
    check("stripline Cohn vs Pozar, w/b=1, er=1 [ohm]", stripline_cohn(1.0, 1.0, 1.0), 30 * math.pi / 1.441, 0.02)
    # 50 ohm stripline in air has w/b ~ 1.4 (Pozar: 30*pi/50 - 0.441 = 1.444)
    check("stripline 50 ohm width, er=1, b=1 [mm]", solve_width(50, lambda w: stripline_cohn(w, 1.0, 1.0)), 1.444, 0.03)
    # FR-4 (er ~ 4) stripline delay ~ 6.7 ps/mm (~170 ps/inch)
    check("stripline delay er=4 [ps/mm]", delay_ps_per_mm(4.0), 6.67, 0.01)
    n_bad = checks.count(False)
    print("selftest passed" if n_bad == 0 else f"SELFTEST FAILED ({n_bad})")
    return 1 if n_bad else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("trace-width", help="IPC-2221 width for a current")
    s.add_argument("--current", type=float, required=True, help="A")
    s.add_argument("--rise", type=float, default=10, help="allowed temperature rise [C] (default 10)")
    s.add_argument("--oz", type=float, default=1, help="copper weight [oz/ft^2] (default 1)")
    s.add_argument("--internal", action="store_true", help="inner layer")
    s.add_argument("--length", type=float, help="trace length [mm] for resistance / voltage drop")
    s.set_defaults(fn=cmd_trace_width)

    s = sub.add_parser("microstrip", help="outer-layer trace over a plane")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--w", type=float, help="trace width [mm]")
    g.add_argument("--z0", type=float, help="target impedance -> solve width")
    s.add_argument("--h", type=float, required=True, help="dielectric height to the reference plane [mm]")
    s.add_argument("--er", type=float, default=4.3, help="relative permittivity (default 4.3, FR-4)")
    s.add_argument("--t", type=float, default=0.035, help="copper thickness [mm] (default 0.035 = 1 oz)")
    s.set_defaults(fn=cmd_microstrip)

    s = sub.add_parser("stripline", help="inner-layer trace centred between two planes")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--w", type=float, help="trace width [mm]")
    g.add_argument("--z0", type=float, help="target impedance -> solve width")
    s.add_argument("--b", type=float, required=True, help="plane-to-plane spacing [mm]")
    s.add_argument("--er", type=float, default=4.3)
    s.add_argument("--t", type=float, default=0.018, help="copper thickness [mm] (default 0.018 = 0.5 oz)")
    s.set_defaults(fn=cmd_stripline)

    s = sub.add_parser("diff", help="edge-coupled differential pair")
    s.add_argument("--kind", choices=["microstrip", "stripline"], default="microstrip")
    s.add_argument("--w", type=float, required=True, help="trace width [mm]")
    s.add_argument("--s", type=float, required=True, help="edge-to-edge spacing [mm]")
    s.add_argument("--h", type=float, required=True, help="microstrip: height to plane; stripline: plane spacing b [mm]")
    s.add_argument("--er", type=float, default=4.3)
    s.add_argument("--t", type=float, default=0.035)
    s.set_defaults(fn=cmd_diff)

    s = sub.add_parser("via", help="via resistance and current")
    s.add_argument("--drill", type=float, required=True, help="drilled hole diameter [mm]")
    s.add_argument("--plating", type=float, default=25, help="barrel plating [um] (default 25)")
    s.add_argument("--length", type=float, default=1.6, help="board thickness / via length [mm]")
    s.add_argument("--rise", type=float, default=10)
    s.set_defaults(fn=cmd_via)

    s = sub.add_parser("skew", help="length mismatch allowed by a skew budget")
    s.add_argument("--skew-ps", type=float, required=True)
    s.add_argument("--eeff", type=float, default=3.4, help="effective permittivity (microstrip ~3.0-3.4, stripline = eps_r)")
    s.set_defaults(fn=cmd_skew)

    sub.add_parser("selftest", help="verify formulas").set_defaults(fn=None)

    a = p.parse_args(argv)
    if a.cmd == "selftest":
        return selftest()
    try:
        a.fn(a)
    except (ValueError, ZeroDivisionError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
