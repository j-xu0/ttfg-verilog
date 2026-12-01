#!/usr/bin/env python3
"""Stage real-GTKWave screenshot shots for the demo waveforms.

Runs the five short sims in test/demo_waves.py one at a time (each drops
test/tb.fst), then stages per-shot files:

    test/waves/demo-<name>.fst    ignored build output, regenerate anytime
    docs/shots/demo-<name>.gtkw   curated signals, 1600x900 window
    docs/shots/demo-<name>.tcl    zoom range + primary marker for the shot

Signal paths are resolved against the actual FST, so a renamed hierarchy
fails here instead of silently dropping traces in GTKWave. Time windows
come from the JSON traces the sims record.

Usage:
    python3 scripts/gen_demo_shots.py
    # then per docs/shots.md, e.g.:
    gtkwave test/waves/demo-spi.fst docs/shots/demo-spi.gtkw -S docs/shots/demo-spi.tcl

FSTs are gitignored (*.fst); the .gtkw/.tcl files are committed.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WAVES = ROOT / "test" / "waves"
SHOTS = ROOT / "docs" / "shots"
TRACES = ROOT / "test" / "demo_traces"

DEMOS = {
    "demo-spi": "demo_spi",
    "demo-trapezoid": "demo_trapezoid",
    "demo-cruise": "demo_cruise",
    "demo-enable-drop": "demo_enable_drop",
    "demo-encoder-fault": "demo_encoder_fault",
}

# shot -> (title, [wanted signal paths], window fn, marker fn, marker note)
# Bit selects like tb.ui_in[1] are valid save-file entries.
TRACKS = {
    "demo-spi": ["tb.ui_in[1]", "tb.ui_in[0]", "tb.ui_in[2]", "tb.uo_out[6]"],
    "demo-trapezoid": ["tb.uo_out[0]", "tb.user_project.velocity_command"],
    "demo-cruise": ["tb.uo_out[0]", "tb.user_project.velocity_command"],
    "demo-enable-drop": ["tb.ui_in[5]", "tb.uo_out[0]", "tb.user_project.busy"],
    "demo-encoder-fault": ["tb.ui_in[3]", "tb.ui_in[4]", "tb.uo_out[0]",
                           "tb.uo_out[3]"],
}

TITLES = {
    "demo-spi": "SPI Transaction",
    "demo-trapezoid": "Full Movement Profile",
    "demo-cruise": "Flat 4 kHz Max Speed Cruise",
    "demo-enable-drop": "Enable Deasserted Mid-Movement",
    "demo-encoder-fault": "Illegal Encode Transition",
}

COLORS = ["@28", "@29", "@24", "@25", "@26", "@27"]


def load(name):
    payload = json.loads((TRACES / f"{name.replace('-', '_')}.json").read_text())
    return payload["signals"], payload.get("meta", {})


def bit_series(pts, bit):
    return [[t, (v >> bit) & 1] for t, v in pts]


def windows(name):
    """Return (t0, t1, t_marker) in ps for a shot."""
    sig, meta = load(DEMOS[name])
    if name == "demo-spi":
        cs = bit_series(sig["ui_in"], 1)
        fall = next(t for t, v in cs if v == 0)
        rise = max(t for t, v in cs if v == 1)
        return max(0, fall - 8_000_000), rise + 8_000_000, rise
    if name in ("demo-trapezoid", "demo-cruise"):
        rises = meta["rises"]
        if name == "demo-trapezoid":
            gaps = [b - a for a, b in zip(rises, rises[1:])]
            m = min(range(len(gaps)), key=gaps.__getitem__)
            return (rises[0] - 4_000_000_000, rises[-1] + 6_000_000_000,
                    rises[m])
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
        mid = rises[best_start + len(best) // 2]
        return mid - 8_000_000_000, mid + 8_000_000_000, mid
    if name == "demo-enable-drop":
        t = meta["t_drop"]
        return t - 6_000_000_000, t + 3_000_000_000, t
    t = meta["t_fault"]
    return t - 6_000_000_000, t + 4_000_000_000, t


def scan_fst(fst):
    """Return the set of exact hierarchical signal paths in an FST."""
    known = set()
    scope = []
    proc = subprocess.Popen(["fst2vcd", str(fst)], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True)
    assert proc.stdout is not None
    for line in proc.stdout:
        if line.startswith("$scope"):
            scope.append(line.split()[2])
        elif line.startswith("$upscope"):
            if scope:
                scope.pop()
        elif line.startswith("$enddefinitions"):
            break
        else:
            m = re.match(r"\$var\s+\w+\s+\d+\s+\S+\s+(\S+)(?:\s+(\[[^\]]+\]))?",
                         line)
            if m:
                known.add(".".join(scope + [m.group(1) + (m.group(2) or "")]))
    proc.stdout.close()
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    return known


def resolve(known, path):
    """Check a wanted path (bit select or bare multibit) against the FST."""
    m = re.match(r"^(.*)\[(\d+)\]$", path)
    if m:
        base, bit = m.group(1), int(m.group(2))
        hit = next((k for k in known if k.rsplit("[", 1)[0] == base
                    and k.startswith(base + "[")), None)
        if hit is None:
            return None
        lo, hi = (int(x) for x in
                  re.search(r"\[(\d+):(\d+)\]", hit).groups())
        if min(lo, hi) <= bit <= max(lo, hi):
            return path
        return None
    ranged = re.match(r"^(.*)\[\d+:\d+\]$", path)
    base = ranged.group(1) if ranged else path
    hits = [k for k in known if re.sub(r"\[\d+:\d+\]$", "", k) == base]
    if not hits:
        return None
    # Shallowest first: the top-level wire, not a nested same-named port.
    return min(hits, key=lambda k: k.count("."))


def fmt(ps):
    if ps >= 1_000_000_000:
        return f"{ps / 1_000_000_000:.6f}ms"
    if ps >= 1_000_000:
        return f"{ps / 1_000_000:.3f}us"
    return f"{ps / 1_000:.1f}ns"


def run_sims():
    tb_fst = ROOT / "test" / "tb.fst"
    for shot, demo in DEMOS.items():
        print(f"== sim {demo}", flush=True)
        r = subprocess.run(
            ["make", "-C", str(ROOT / "test"),
             "COCOTB_TEST_MODULES=demo_waves",
             f"COCOTB_TEST_FILTER=demo_waves\\.{demo}$",
             f"SIM_BUILD=sim_build/shot-{shot}"],
            cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0 or not tb_fst.exists():
            print(r.stdout[-3000:] if r.stdout else "", flush=True)
            raise SystemExit(f"sim {demo} failed")
        dest = WAVES / f"{shot}.fst"
        dest.write_bytes(tb_fst.read_bytes())
        print(f"   {dest.relative_to(ROOT)}  ({dest.stat().st_size:,} B)",
              flush=True)


def write_shot(shot):
    fst = WAVES / f"{shot}.fst"
    known = scan_fst(fst)
    missing = [p for p in TRACKS[shot] if resolve(known, p) is None]
    if missing:
        raise SystemExit(f"{shot}: signals not in FST: {missing}")
    t0, t1, tm = windows(shot)
    save = SHOTS / f"{shot}.gtkw"
    lines = [
        "[*]",
        f"[*] {TITLES[shot]} - generated by scripts/gen_demo_shots.py",
        "[*] Open with:",
        f"[*] gtkwave ../../test/waves/{shot}.fst {shot}.gtkw -S {shot}.tcl",
        "[*]",
        f'[dumpfile] "{shot}.fst"',
        "[timestart] 0",
        "[size] 1600 900",
        "[treeopen] tb.",
        "[sst_width] 300",
        "[signals_width] 230",
        "[sst_expanded] 1",
        "[sst_vpaned_height] 180",
    ]
    for color, path in zip(COLORS, TRACKS[shot]):
        lines += [color, path]
    lines += ["[pattern_trace] 1", "[pattern_trace] 0", ""]
    save.write_text("\n".join(lines))
    tcl = SHOTS / f"{shot}.tcl"
    tcl.write_text(
        f"gtkwave::setZoomRangeTimes {fmt(t0)} {fmt(t1)}\n"
        f"gtkwave::setMarker {fmt(tm)}\n")
    print(f"{save.relative_to(ROOT)}, {tcl.name}  "
          f"[{fmt(t0)} .. {fmt(t1)}] marker {fmt(tm)}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-only", action="store_true",
                        help="skip sims; stage from existing FSTs and traces")
    args = parser.parse_args()
    WAVES.mkdir(parents=True, exist_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)
    if not args.stage_only:
        run_sims()
    print()
    for shot in DEMOS:
        write_shot(shot)
    print(f"\nStaged in {WAVES} (ignored) and {SHOTS} (committed).")


if __name__ == "__main__":
    sys.exit(main())
