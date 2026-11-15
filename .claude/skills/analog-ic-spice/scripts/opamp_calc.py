#!/usr/bin/env python3
"""First-cut sizing of a two-stage Miller-compensated CMOS op-amp.

Classic square-law procedure (Allen & Holberg, "CMOS Analog Circuit Design",
two-stage op-amp design procedure). Topology: NMOS input pair M1/M2, PMOS
mirror load M3/M4, NMOS tail M5, PMOS common-source second stage M6, NMOS
current sink M7, Miller capacitor Cc between the first-stage output and OUT.

Square law with K' = mu*Cox:  I_D = (K'/2)(W/L)(V_ov)^2.
The result is a starting point only: re-size with gm/Id tables for short-channel
processes and verify every number in SPICE.
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass


@dataclass
class Spec:
    vdd: float          # V
    vss: float          # V
    gbw: float          # Hz
    cl: float           # F
    sr: float           # V/s
    icmr_min: float     # V
    icmr_max: float     # V
    kn: float           # A/V^2  (mu_n * Cox)
    kp: float           # A/V^2  (mu_p * Cox)
    vtn: float          # V, nominal NMOS threshold
    vtp: float          # V, magnitude of PMOS threshold
    vt_var: float = 0.15    # V, threshold spread used for worst-case ICMR
    lambda_n: float = 0.04  # 1/V
    lambda_p: float = 0.05  # 1/V
    cc: float | None = None  # F, override the Miller capacitor
    min_wl: float = 1.0      # smallest W/L allowed
    wl_step: float = 0.5     # W/L values are rounded up to this step before later steps use them (0 = no rounding)


def _round_wl(x: float, s: "Spec") -> float:
    x = max(x, s.min_wl)
    if s.wl_step > 0:
        x = math.ceil(x / s.wl_step - 1e-9) * s.wl_step
    return x


def size(spec: Spec) -> dict[str, float]:
    s = spec
    vtn_max, vtn_min = s.vtn + s.vt_var, s.vtn - s.vt_var
    vtp_max = s.vtp + s.vt_var

    # 1) Miller cap for ~60 deg phase margin (p2 >= 2.2 GBW, z >= 10 GBW)
    cc = s.cc if s.cc is not None else 0.22 * s.cl
    # 2) Tail current from slew rate
    i5 = s.sr * cc
    # 3) M3/M4 from the maximum input common-mode voltage
    v3 = s.vdd - s.icmr_max - vtp_max + vtn_min
    if v3 <= 0:
        raise ValueError("ICMR max too high for this supply / threshold: no headroom for M3")
    wl3 = _round_wl(i5 / (s.kp * v3 ** 2), s)
    # 4) Input pair from GBW
    gm1 = 2 * math.pi * s.gbw * cc
    wl1 = _round_wl(gm1 ** 2 / (s.kn * i5), s)
    # 5) Tail transistor from the minimum input common-mode voltage
    beta1 = s.kn * wl1
    vds5 = s.icmr_min - s.vss - math.sqrt(i5 / beta1) - vtn_max
    if vds5 <= 0.1:
        raise ValueError(f"V_DS5(sat) = {vds5:.3f} V: ICMR min too low -- raise it, raise I5 or enlarge M1")
    wl5 = _round_wl(2 * i5 / (s.kn * vds5 ** 2), s)
    # 6) Second stage: gm6 for the RHP zero (>= 10 gm1) and p2 (>= 2.2 GBW)
    gm6 = max(10 * gm1, 2.2 * gm1 * s.cl / cc)
    gm4 = math.sqrt(s.kp * wl3 * i5)            # I4 = I5/2, (W/L)4 = (W/L)3
    wl6 = _round_wl(wl3 * gm6 / gm4, s)            # V_SG6 = V_SG4 (no systematic offset)
    i6 = gm6 ** 2 / (2 * s.kp * wl6)
    # 7) Current sink mirrors the tail
    wl7 = _round_wl(wl5 * i6 / i5, s)

    av1 = 2 * gm1 / (i5 * (s.lambda_n + s.lambda_p))
    av2 = gm6 / (i6 * (s.lambda_n + s.lambda_p))
    av = av1 * av2
    supply = s.vdd - s.vss
    return {
        "Cc_F": cc, "I5_A": i5, "I6_A": i6,
        "WL1=WL2": wl1, "WL3=WL4": wl3, "WL5": wl5, "WL6": wl6, "WL7": wl7,
        "gm1_S": gm1, "gm4_S": gm4, "gm6_S": gm6, "VDS5sat_V": vds5,
        "Av1": av1, "Av2": av2, "Av": av, "Av_dB": 20 * math.log10(av),
        "Power_W": (i5 + i6) * supply,
        "Vout_max_V": s.vdd - math.sqrt(2 * i6 / (s.kp * wl6)),
        "Vout_min_V": s.vss + math.sqrt(2 * i6 / (s.kn * wl7)),
    }


def fmt(v: float) -> str:
    for scale, unit in ((1e-12, "p"), (1e-9, "n"), (1e-6, "u"), (1e-3, "m")):
        if abs(v) < scale * 1000:
            return f"{v / scale:.3g}{unit}"
    return f"{v:.4g}"


def report(r: dict[str, float]) -> str:
    lines = ["Two-stage Miller op-amp -- first-cut sizing (square law)", "-" * 56]
    for k, v in r.items():
        if k.startswith("WL"):
            lines.append(f"  {k:<12} {v:9.2f}")
        elif k in ("Av1", "Av2", "Av"):
            lines.append(f"  {k:<12} {v:9.0f} V/V")
        elif k == "Av_dB":
            lines.append(f"  {k:<12} {v:9.1f} dB")
        else:
            lines.append(f"  {k:<12} {fmt(v):>9}")
    lines.append("Next: pick L (2-5x Lmin for M3-M7), W = (W/L)*L, then verify .op/.ac/.tran/.noise in SPICE.")
    return "\n".join(lines)


def selftest() -> int:
    """Allen & Holberg two-stage design example: +/-2.5 V, GBW 5 MHz, CL 10 pF,
    SR 10 V/us, ICMR -1..2 V, K'n 110u, K'p 50u, VT 0.7 +/- 0.15, Cc chosen as 3 pF.
    Book results: I5 30 uA, (W/L)3 15, (W/L)1 ~3, (W/L)5 4.5, gm6 942.5 uS,
    (W/L)6 94, I6 95 uA, (W/L)7 14, power ~0.62 mW."""
    spec = Spec(vdd=2.5, vss=-2.5, gbw=5e6, cl=10e-12, sr=10e6, icmr_min=-1.0, icmr_max=2.0,
                kn=110e-6, kp=50e-6, vtn=0.7, vtp=0.7, cc=3e-12)
    r = size(spec)
    expected = {"I5_A": 30e-6, "WL3=WL4": 15.0, "WL1=WL2": 3.0, "WL5": 4.5, "gm6_S": 942.5e-6,
                "WL6": 94.25, "I6_A": 94.25e-6, "WL7": 14.1, "Power_W": 0.62e-3}
    failures = [f"{k}: got {r[k]:.4g}, expected ~{v:.4g}"
                for k, v in expected.items() if abs(r[k] - v) / v > 0.03]
    print(report(r))
    if failures:
        print("SELFTEST FAILED:\n  " + "\n  ".join(failures))
        return 1
    print("selftest passed (matches the textbook example within 3 %)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--selftest", action="store_true", help="reproduce the textbook example and check it")
    for name, hlp in [("vdd", "positive supply [V]"), ("vss", "negative supply [V]"),
                      ("gbw", "gain-bandwidth [Hz]"), ("cl", "load capacitance [F]"),
                      ("sr", "slew rate [V/s]"), ("icmr-min", "min input common mode [V]"),
                      ("icmr-max", "max input common mode [V]"), ("kn", "NMOS mu*Cox [A/V^2]"),
                      ("kp", "PMOS mu*Cox [A/V^2]"), ("vtn", "NMOS |VT| [V]"), ("vtp", "PMOS |VT| [V]")]:
        p.add_argument(f"--{name}", type=float, help=hlp)
    p.add_argument("--vt-var", type=float, default=0.15, help="threshold spread for worst case [V]")
    p.add_argument("--lambda-n", type=float, default=0.04)
    p.add_argument("--lambda-p", type=float, default=0.05)
    p.add_argument("--cc", type=float, help="override Miller capacitor [F]")
    p.add_argument("--wl-step", type=float, default=0.5, help="round W/L up to this step (0 = exact)")
    a = p.parse_args(argv)

    if a.selftest:
        return selftest()
    required = ["vdd", "vss", "gbw", "cl", "sr", "icmr_min", "icmr_max", "kn", "kp", "vtn", "vtp"]
    missing = [r for r in required if getattr(a, r) is None]
    if missing:
        p.error("missing: " + ", ".join("--" + m.replace("_", "-") for m in missing))
    spec = Spec(vdd=a.vdd, vss=a.vss, gbw=a.gbw, cl=a.cl, sr=a.sr, icmr_min=a.icmr_min,
                icmr_max=a.icmr_max, kn=a.kn, kp=a.kp, vtn=a.vtn, vtp=a.vtp, vt_var=a.vt_var,
                lambda_n=a.lambda_n, lambda_p=a.lambda_p, cc=a.cc, wl_step=a.wl_step)
    try:
        print(report(size(spec)))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
