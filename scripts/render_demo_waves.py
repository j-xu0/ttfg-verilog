#!/usr/bin/env python3
"""Render GTKWave-style demo waveform PNGs from recorded demo traces.

Reads test/demo_traces/*.json (recorded by test/demo_waves.py, one
(time_ps, value) change-list per signal) and plots a small curated set of
dark-theme digital/analog shots that read like GTKWave screen captures.

Usage:
    python3 scripts/render_demo_waves.py          # render PNGs from traces
    python3 scripts/render_demo_waves.py --regen  # re-run the demo sims first
    python3 scripts/render_demo_waves.py --only trapezoid_full cruise_top
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
TRACES = ROOT / "test" / "demo_traces"
OUT = ROOT / "experiments" / "docs" / "images"

BG = "#000000"
GRID = "#3a3a3a"
FG = "#ffffff"
DIM = "#9a9a9a"

TRACE_COLORS = ["#ffd500", "#00e5ff", "#7dff5e", "#ff5ea8", "#ff6b4a", "#c792ea"]

# Chip pins: ui_in = {2:unused, SCLK:0, CS_n:1, MOSI:2, ENC_A:3, ENC_B:4, EN:5},
# uo_out = {STEP:0, DIR:1, DRV_EN:2, INT:3, MISO:6}.


def load(name):
    path = TRACES / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"missing {path}; re-run with --regen")
    payload = json.loads(path.read_text())
    return payload["signals"], payload.get("meta", {})


def windowed(pts, t0, t1):
    """Clip a change-list to [t0, t1], carrying the pre-window value across."""
    cur = pts[0][1] if pts else 0
    out = []
    for t, v in pts:
        if t < t0:
            cur = v
        elif t <= t1:
            out.append([t, v])
    if not out or out[0][0] > t0:
        out.insert(0, [t0, cur])
    out.append([t1, out[-1][1]])
    return out


def bit_series(pts, bit):
    return [[t, (v >> bit) & 1] for t, v in pts]


def pick_unit(span_ps):
    if span_ps >= 2_000_000_000:
        return 1_000_000, "ms"
    if span_ps >= 2_000_000:
        return 1_000, "us"
    return 1, "ns"


def draw_digital(ax, pts, t0, t1, color, scale, *, vmin=0, vmax=1):
    seg = windowed(pts, t0, t1)
    xs = [p[0] / scale for p in seg]
    ys = [vmin + (p[1] > 0) * (vmax - vmin) if vmax - vmin == 1 else p[1]
          for p in seg]
    ax.plot(xs, ys, color=color, lw=1.5, drawstyle="steps-post")
    ax.fill_between(xs, ys, vmin, step="post", color=color, alpha=0.07)
    ax.set_ylim(vmin - 0.25, vmax + 0.25)
    ax.set_yticks([])


def draw_analog(ax, pts, t0, t1, color, scale):
    seg = windowed(pts, t0, t1)
    xs = [p[0] / scale for p in seg]
    ys = [p[1] for p in seg]
    ax.plot(xs, ys, color=color, lw=1.4, drawstyle="steps-post")
    ax.fill_between(xs, ys, min(ys), step="post", color=color, alpha=0.12)
    lo, hi = min(ys), max(ys)
    pad = max(1, (hi - lo) * 0.15)
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_yticks([lo, hi] if hi != lo else [lo])
    ax.yaxis.tick_right()
    ax.tick_params(labelright=True, labelleft=False, colors=DIM, labelsize=7)
    return lo, hi


def _x_yaxes(ax):
    from matplotlib.transforms import blended_transform_factory
    return blended_transform_factory(ax.transData, ax.transAxes)


def assemble(title, subtitle, tracks, t0, t1, markers=(), note=None):
    """tracks: list of (label, kind, pts, color) with kind in digital/analog."""
    scale, unit = pick_unit(t1 - t0)
    n = len(tracks)
    fig_h = 2.6 + 0.95 * n
    fig, axes = plt.subplots(n, 1, figsize=(10, fig_h), sharex=True,
                             gridspec_kw={"hspace": 0.12})
    if n == 1:
        axes = [axes]
    fig.patch.set_facecolor(BG)
    for ax in axes:
        ax.set_facecolor(BG)
        ax.tick_params(colors=FG, labelsize=8)
        for spine in ax.spines.values():
            spine.set_color("#555555")
        ax.grid(True, axis="x", color=GRID, lw=0.6, linestyle=":")
        ax.set_xlim(t0 / scale, t1 / scale)
    for ax, (label, kind, pts, color) in zip(axes, tracks):
        ax.set_ylabel(label, rotation=0, ha="right", va="center",
                      fontfamily="monospace", fontsize=9, color=FG)
        ax.yaxis.set_label_coords(-0.015, 0.5)
        if kind == "analog":
            draw_analog(ax, pts, t0, t1, color, scale)
        else:
            draw_digital(ax, pts, t0, t1, color, scale)
    axes[0].xaxis.tick_top()
    axes[0].set_xlabel("")
    axes[0].text(1.0, 1.05, f"Time ({unit})", transform=axes[0].transAxes,
                 ha="right", va="bottom", fontsize=8, color=DIM)
    axes[-1].tick_params(labelbottom=False)
    for t, text in markers:
        for ax in axes:
            ax.axvline(t / scale, color="#bbbbbb", lw=0.9, linestyle="--",
                       alpha=0.8)
        axes[-1].text(t / scale, 0.06, text,
                      transform=_x_yaxes(axes[-1]),
                      ha="center", va="bottom", fontsize=7.5, color=FG,
                      bbox={"facecolor": BG, "edgecolor": "#777777",
                            "boxstyle": "round,pad=0.2"})
    fig.text(0.155, 0.955, title, fontsize=11, fontweight="bold", color=FG,
             va="top", ha="left")
    fig.text(0.155, 0.918, subtitle, fontsize=8, color=DIM, va="top",
             ha="left")
    if note:
        fig.text(0.155, 0.02, note, fontsize=7, color="#666666", va="bottom",
                 ha="left")
    fig.text(0.985, 0.02, "scripts/render_demo_waves.py (matplotlib, GTKWave-style)",
             fontsize=7, color="#666666", va="bottom", ha="right")
    fig.subplots_adjust(left=0.155, right=0.94, top=0.84, bottom=0.08)
    return fig


def signed14(raw):
    return raw - 16384 if raw >= 8192 else raw


def shot_spi_transaction():
    sig, _ = load("demo_spi")
    ui, uo = sig["ui_in"], sig["uo_out"]
    cs = bit_series(ui, 1)
    t_first_fall = next(t for t, v in cs if v == 0)
    t_last_rise = max(t for t, v in cs if v == 1)
    t0, t1 = t_first_fall - 8_000_000, t_last_rise + 8_000_000
    tracks = [
        ("cs_n", "digital", bit_series(ui, 1), TRACE_COLORS[0]),
        ("sclk", "digital", bit_series(ui, 0), TRACE_COLORS[1]),
        ("mosi", "digital", bit_series(ui, 2), TRACE_COLORS[2]),
        ("miso", "digital", bit_series(uo, 6), TRACE_COLORS[3]),
    ]
    rises = [t for (t, v), (p, u) in zip(cs[1:], cs) if v == 1 and u == 0]
    markers = [(t, "commit") for t in rises if t0 <= t <= t1]
    fig = assemble("SPI setup while disabled", "PLAN write, TARGET queue, status read",
                   tracks, t0, t1, markers)
    return fig, "demo_spi_transaction.png"


def shot_trapezoid_full():
    sig, meta = load("demo_trapezoid")
    rises = meta["rises"]
    t0, t1 = rises[0] - 4_000_000_000, rises[-1] + 6_000_000_000
    tracks = [
        ("step", "digital", bit_series(sig["uo_out"], 0), TRACE_COLORS[0]),
        ("vel_cmd", "analog", [[t, signed14(v)] for t, v in sig["velcmd"]],
         TRACE_COLORS[1]),
    ]
    gaps = [b - a for a, b in zip(rises, rises[1:])]
    m = min(range(len(gaps)), key=gaps.__getitem__)
    markers = [(rises[0], "first step"),
               (rises[m], f"peak ({gaps[m]/1e6:.0f} us gap)"),
               (rises[-1], "last step")]
    fig = assemble("400-step triangle: STEP gaps shrink, then grow",
                   "accel-only profile, no cruise; vel_cmd is the P-stage command driving STEP",
                   tracks, t0, t1, markers)
    return fig, "demo_trapezoid_full.png"


def shot_trapezoid_peak():
    sig, meta = load("demo_trapezoid")
    rises = meta["rises"]
    gaps = [b - a for a, b in zip(rises, rises[1:])]
    m = min(range(len(gaps)), key=gaps.__getitem__)
    i0, i1 = max(0, m - 4), min(len(rises) - 1, m + 4)
    t0 = rises[i0] - gaps[max(0, i0 - 1)] * 0.5
    t1 = rises[i1] + gaps[min(len(gaps) - 1, i1)] * 0.5
    tracks = [
        ("step", "digital", bit_series(sig["uo_out"], 0), TRACE_COLORS[0]),
        ("vel_cmd", "analog", [[t, signed14(v)] for t, v in sig["velcmd"]],
         TRACE_COLORS[1]),
    ]
    fig = assemble("Peak rate: 8 STEPs at minimum spacing",
                   f"first gap {gaps[0]/1e6:.0f} us vs peak gap {gaps[m]/1e6:.0f} us",
                   tracks, t0, t1)
    return fig, "demo_trapezoid_peak.png"


def shot_cruise_top():
    sig, meta = load("demo_cruise")
    rises = meta["rises"]
    gaps = [b - a for a, b in zip(rises, rises[1:])]
    run, best, start, best_start = [], [], 0, 0
    for i, g in enumerate(gaps):
        if 240_000_000 <= g <= 260_000_000:
            if not run:
                start = i
            run.append(i)
        else:
            if len(run) > len(best):
                best, best_start = run, start
            run = []
    if len(run) > len(best):
        best, best_start = run, start
    if best:
        mid = rises[best_start + len(best) // 2]
        t0, t1 = mid - 8_000_000_000, mid + 8_000_000_000
    else:
        t0, t1 = rises[len(rises)//3], rises[2*len(rises)//3]
    tracks = [
        ("step", "digital", bit_series(sig["uo_out"], 0), TRACE_COLORS[0]),
        ("vel_cmd", "analog", [[t, signed14(v)] for t, v in sig["velcmd"]],
         TRACE_COLORS[1]),
    ]
    fig = assemble("1200-step move: flat 4 kHz cruise top",
                   "middle of the cruise: constant 250 us spacing, vel_cmd saturated flat",
                   tracks, t0, t1)
    return fig, "demo_cruise_top.png"


def shot_enable_drop():
    sig, meta = load("demo_enable_drop")
    t_drop = meta["t_drop"]
    t0, t1 = t_drop - 6_000_000_000, t_drop + 3_000_000_000
    tracks = [
        ("enable", "digital", bit_series(sig["ui_in"], 5), TRACE_COLORS[0]),
        ("step", "digital", bit_series(sig["uo_out"], 0), TRACE_COLORS[1]),
        ("busy", "digital", sig["busy"], TRACE_COLORS[4]),
    ]
    fig = assemble("Enable falls mid-ramp: STEP stops, move aborts",
                   "pins inhibited combinationally; abort latches INT until a status read",
                   tracks, t0, t1, [(t_drop, "enable falls")])
    return fig, "demo_enable_drop.png"


def shot_encoder_fault():
    sig, meta = load("demo_encoder_fault")
    t_fault = meta["t_fault"]
    ui, uo = sig["ui_in"], sig["uo_out"]
    t0 = ui[0][0] - 2_000_000
    t1 = uo[-1][0] + 2_000_000
    tracks = [
        ("enc_a", "digital", bit_series(ui, 3), TRACE_COLORS[0]),
        ("enc_b", "digital", bit_series(ui, 4), TRACE_COLORS[1]),
        ("int", "digital", bit_series(uo, 3), TRACE_COLORS[4]),
    ]
    fig = assemble("Illegal encoder jump latches a fault",
                   "diagonal 2-bit transition; INT held until a status read acks it",
                   tracks, t0, t1, [(t_fault, "illegal jump")])
    return fig, "demo_encoder_fault.png"


SHOTS = {
    "spi_transaction": shot_spi_transaction,
    "trapezoid_full": shot_trapezoid_full,
    "trapezoid_peak": shot_trapezoid_peak,
    "cruise_top": shot_cruise_top,
    "enable_drop": shot_enable_drop,
    "encoder_fault": shot_encoder_fault,
}

DEMOS = [
    "demo_spi",
    "demo_trapezoid",
    "demo_cruise",
    "demo_enable_drop",
    "demo_encoder_fault",
]


def regen_traces():
    procs = {}
    for demo in DEMOS:
        cmd = ["make", "-C", str(ROOT / "test"),
               "COCOTB_TEST_MODULES=demo_waves",
               f"COCOTB_TEST_FILTER=demo_waves\\.{demo}$",
               f"SIM_BUILD=sim_build/{demo}"]
        log = open(f"/tmp/regen-{demo}.log", "w")
        procs[demo] = (subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT), log)
    failed = []
    for demo, (proc, log) in procs.items():
        if proc.wait(timeout=3600) != 0:
            failed.append(demo)
        log.close()
    if failed:
        raise SystemExit(f"demo sims failed: {failed} (see /tmp/regen-<demo>.log)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regen", action="store_true",
                        help="re-run the demo sims before rendering")
    parser.add_argument("--only", nargs="+", choices=sorted(SHOTS),
                        help="render only these shots")
    args = parser.parse_args()

    if args.regen:
        regen_traces()

    OUT.mkdir(parents=True, exist_ok=True)
    names = args.only or sorted(SHOTS)
    for name in names:
        fig, fname = SHOTS[name]()
        dest = OUT / fname
        fig.savefig(dest, dpi=160, facecolor=BG)
        plt.close(fig)
        print(f"{dest.relative_to(ROOT)}  ({dest.stat().st_size:,} B)")


if __name__ == "__main__":
    sys.exit(main())
