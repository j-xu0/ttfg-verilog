# Verification

Results come before procedure. The full per-test record lives in
docs/test-evidence.md, and every count below comes from the 2026-12-08 runs
on commit 3cea861.

| Suite | Tests | Passing | Source |
|---|---|---|---|
| Module sweep (pytest, five files) | 18 nodes | 18 / 18, 107 s wall | CI test.yaml, same command as below |
| Chip integration (make) | 19 | 19 / 19, 1426 s wall | test/results.xml |
| Host HAL (ctest) | 2 | 2 / 2 | hal/build |

Install Icarus Verilog and make, then run from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
python -m pytest test/test_spi.py test/test_encoder.py test/test_timebase.py test/test_step_dir.py test/test_shared_controller.py -q
make -C test -B
```

Run only the sustained blockage/release test with
`make -C test COCOTB_TEST_FILTER=sustained_motor_blockage_and_release`.
It runs a trapezoidal 0 → 1200 → 0 step round trip at maximum acceleration and
the 4 kHz ceiling, with a one-second encoder hold during the outward cruise and
30 ms pauses at each target. Recovery requires no new command. The simulation
uses the normal clock rate and can take several minutes to run.

The pytest runners compile each module and run cocotb assertions.
Each suite contains many directed cases:

- Timebase: divider contract across divisors including 10000x default. Generated ROM
  reproducibility is checked alongside the shared controller tests.
- Shared controller: both captured/stable configurations, all 8 acceleration profiles,
  sampled input isolation, fixed-Kp feedback without feedforward, reserved gain
  codes, cancellation and completion within 2,000 clocks.
- Pulse generator: signed/fractional rate counts, rate cap, high/low widths,
  DIR setup/hold, enable setup, reversals, zero rate, and safety aborts. An
  independent unreduced phase model checks every cycle across default, coprime,
  split-phase, one-cycle timing and boundary parameter configurations.
- SPI: all registers and signed endpoints, truncation/masking, atomic commit,
  every short frame length, overlong/empty frames, reserved address, status
  snapshot, busy at start/during/commit, reset while selected, physical rising-edge
  MISO sampling, and minimum supported SCLK timing at varied clock phases.
- Encoder: all four stationary startup phases, both directions, holding a phase,
  all invalid two-bit transitions, sticky fault, counting after fault, signed
  wrap in both directions, and reset recovery.

The Makefile compiles `tt_um_j_xu0_stepper` through `tb.v` and runs integration
tests at 10 MHz clk / 500 kHz SPI: pins/status/reset, RTL wiring, short moves with
a lost step and shaft disturbance, a one-second shaft blockage during a trapezoidal
round trip followed by release and recovery to the original target without a new
command, abort/fault recovery, both absolute signed
boundaries, and a long move reaching the 4 kHz pulse ceiling followed by the
lowest PLAN codes. Tests also check RTL serial-reference sampling before
workspace reuse and disable/reset during both shared-engine phases. The directed
waveform scenario starts with three SPI setup writes while disabled, then runs a
64-step accel/decel-only move with no cruise and ends with an at-target status
read. Shared module tests sweep transient feedback cancellations and compare
against independent trajectory and fixed-Kp P models. Directed regressions cover
a 20 ns disable during a high STEP between clock edges and enable transitions
around ZERO_POSITION frames. Motor-model tests use external pins with one legal
encoder transition per STEP edge. They verify digital feedback
behavior, not a real motor's mechanics or tuning. Results are `test/results.xml`
and `test/tb.fst`. Planner reset must span a rising clock edge.

For gate-level verification, first harden with the matching GF180 Tiny Tapeout
flow. Place its powered netlist at `test/gate_level_netlist.v` and point
`PDK_ROOT` at a PDK installation containing the `gf180mcuD` directory:

```sh
make -C test -B GATES=yes
```

The hierarchy-dependent wiring, serial-sampling, phase-abort and ZERO_POSITION
qualification tests are skipped with `GATES=yes`;
all external pin tests still run. The retained GF180 GDS workflow separately
handles netlist and PDK setup in GitHub Actions. No gate-level or physical result
is implied by the local RTL tests.

## Waveforms

GTKWave's `fst2vcd` must be on PATH to generate curated save files.
Generate block and chip traces with `python3 scripts/gen_waves.py`, or select a
block with `python3 scripts/gen_waves.py --only shared_controller --no-e2e`.
Outputs go to ignored `test/waves/`; `MANIFEST.txt` lists generated traces.
Each FST has a matching GTKWave save file with curated signals. Open it with
`gtkwave test/waves/shared_controller__stable.gtkw` (use the name in the manifest),
or open an FST directly in Surfer. Regenerate save files after changing templates
with `python3 scripts/gen_wave_saves.py`.

View the integration waveform using `gtkwave test/tb.fst test/tb.gtkw` or `surfer test/tb.fst`.

Committed demo captures live in [docs/waves.md](../docs/waves.md).
Short sims in `test/demo_waves.py` feed `python3 scripts/gen_demo_shots.py`,
which stages per-shot FSTs plus save and Tcl files under `experiments/shots/`
(see [experiments/shots.md](../experiments/shots.md)) for capture with real GTKWave.

The test workflow also checks full-design synthesis and asserts no variable
divider/modulo cells are present. Generic synthesis with Yosys (ABC available)
can be reproduced with:

```sh
yosys -p 'read_verilog -I src src/*.v; synth -top tt_um_j_xu0_stepper; check; stat'
```

For GF180-mapped area measurements, use the filtered Liberty library from the
matching hardening run (or the corresponding PDK library), with Yosys and ABC:

```sh
python3 scripts/measure_gf180_area.py --lib /path/to/gf180.lib --output /tmp/stepper-area
```

The script stores its synthesis commands, log, mapped netlist and area JSON;
results include the Liberty and source hashes. It does not perform placement,
routing, STA, or signoff. The current tip measures 36.3 k um² local and fits 1x1
(42,913 um² final placement); see [the area budget](../experiments/docs/area.md) for the
ledger and the measurement caveats that make small deltas meaningless.
