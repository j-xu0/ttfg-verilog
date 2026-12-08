# Test evidence: what passes and what it proves

This is the tests-pass record for TinyStep. Headline counts come first, then
one row per test stating the single behavior it proves, then the timing
numbers, the input space, reset and negative coverage, what the oracles do and
do not share with the RTL, the gate-level split, sim cost, the waveform
behind each claim, and one bug story. Rerun anything here with the commands
in the section after the headline table.

Prose stays loose on purpose; the tables are the precise part.

## Headline counts

All runs below are on commit 3cea861, 2026-12-08, Icarus Verilog, cocotb 2.0.1.

| Suite | Tests | Passing | Source |
|---|---|---|---|
| Module: SPI framing (test_spi.py) | 3 cocotb cases behind 1 pytest node | 3 / 3 | pytest run 2026-12-08, part of the 18-pass module sweep below |
| Module: quadrature decoder (test_encoder.py) | 2 cocotb cases behind 1 pytest node | 2 / 2 | same sweep |
| Module: clock-enable divider (test_timebase.py) | 1 cocotb case x 3 divisors, 3 pytest nodes | 3 / 3 | same sweep |
| Module: STEP/DIR pulse generator (test_step_dir.py) | pulse contract x 2 param sets, rate demo, old-algorithm equivalence x 8 configs; 10 pytest nodes | 12 / 12 cocotb runs | same sweep |
| Module: shared engine + P control (test_shared_controller.py) | 2 cocotb cases x 2 configs plus ROM reproducibility; 3 pytest nodes | 5 / 5 | same sweep |
| Module sweep total | 18 pytest nodes | 18 / 18, 107 s wall | /tmp run log 2026-12-08, CI test.yaml runs the same file list on every push |
| Chip integration (test.py via make) | 19 cocotb tests | 19 / 19, 1426 s wall | local test/results.xml timestamped 2026-12-08T16:20:23Z (gitignored; CI regenerates and uploads it every push) |
| Host HAL (hal/test, ctest) | 2 binaries, config + move_cmd | 2 / 2 | ctest run 2026-12-08 |
| Toggle coverage (informational, never gates) | whole-design FST toggle rollup | 94 percent after phantom-signal exclusion | scripts/coverage.py over test/tb.fst, coverage workflow |

The previous committed results.xml (2026-11-18, 11 tests, 337 s wall)
predated the profile-sweep and saturation tests; the table above and the
refreshed results.xml reflect the full 19-test run.

## How to rerun

One command per suite, from the repo root. The module sweep takes about two
minutes; the chip run takes several minutes because two tests simulate
hundreds of milliseconds of real time at the normal 10 MHz clock.

| Suite | Command |
|---|---|
| All module tests | python -m pytest test/test_spi.py test/test_encoder.py test/test_timebase.py test/test_step_dir.py test/test_shared_controller.py -q |
| Chip integration, RTL | make -C test -B |
| Chip integration, gate level | make -C test -B GATES=yes (needs test/gate_level_netlist.v and PDK_ROOT pointing at a checkout containing gf180mcuD) |
| One slow test only | make -C test COCOTB_TEST_FILTER=sustained_motor_blockage_and_release |
| Host HAL | cmake -S hal -B hal/build then ctest --test-dir hal/build |
| Toggle coverage | python3 scripts/coverage.py test/tb.fst |

## Chip integration: one row per test

Nineteen cocotb tests in test.py, run at 10 MHz clk and 500 kHz SPI against a
simulated motor that answers every STEP with exactly one legal encoder count
unless a step is deliberately dropped or the shaft is held. Each row is the
one behavior the test exists to prove.

| Test | What it proves, in one sentence |
|---|---|
| ports_status_and_reset | Idle pins sit at zero, config writes while disabled move nothing, and reset away from a clock edge clears a latched fault at once. |
| rtl_register_and_encoder_integration | Internal wiring matches the pin behavior: TARGET and PLAN land in the right registers, short frames are ignored, and four legal counts read back as position 4. |
| closed_loop_moves_and_disturbance | A dropped step gets corrected, a write whose own status word says BUSY changes nothing, and a shaft yank after settling restarts the loop and returns to target. |
| sustained_motor_blockage_and_release | A one-second held shaft during a 0 to 1200 to 0 trip keeps reporting BUSY without faulting, then recovers to the original target with no new command. |
| write_frame_freezes_queued_launch | A TARGET queued while disabled cannot start inside a later write frame, so that frame's own BUSY bit is the exact write verdict. |
| motion_abort_and_fault | Dropping enable mid-move stops the pins and needs a fresh TARGET to restart, and an illegal encoder transition latches a fault that halts output. |
| subcycle_disable_during_step | A 20 ns enable low between clocks kills STEP inside the high pulse and the aborted move emits exactly one STEP total. |
| absolute_encoder_range_fault | Crossing plus 4095 to minus 4096 wraps the counter and latches the range fault, while the negative endpoint itself stays legal. |
| full_speed_and_default_limits | A long move cruises at exactly the 4 kHz ceiling and the weakest PLAN code still steps correctly through planning, feedback, and real encoder counts. |
| serial_reference_sampling | The P stage snapshots the finished reference before the planner reuses the workspace, checked cycle by cycle against a hand-derived command value. |
| shared_engine_abort_phases | Disable and reset during either engine phase clear the pins within a nanosecond and leave no restart without a fresh TARGET. |
| spi_init_short_move | Three setup writes while disabled followed by a 64-step move produce a pure accel-decel profile with no cruise and one STEP per step. |
| fault_acknowledge_and_zero_position | Short reads and writes cannot acknowledge a fault, the four legal counts survive the ack, and zero is rejected while enabled even when settled. |
| zero_position_requires_synchronized_disable | Zeroing needs enable low from the sampled CS assertion through commit; enable moving at any point inside the frame rejects it. |
| deselected_spi_cannot_acknowledge_fault | Frames started while deselected, or deselected mid-read and reselected, drive zero MISO and never clear the fault or interrupt. |
| encoder_event_during_read_preserves_fault | A new encoder event inside a status read makes that read stale, so the fault and interrupt survive it. |
| zero_cancels_disabled_target | Zeroing while disabled wipes a queued TARGET, so the next enable moves nothing. |
| plan_profile_sweep | All 8 PLAN accel codes complete a 16-step move at chip level, covering the accel-table select the module tests cannot reach. |
| far_targets_and_saturation | A 25-count shaft yank mid-move saturates the P stage and the loop still corrects back, then both far signed targets land exactly. |

RTL-only rows (register integration, write-frame freeze, serial sampling,
engine abort phases, synchronized-disable zeroing) probe hierarchy internals
and are skipped with GATES=yes; every other row is pins-only and runs against
the flattened netlist too.

## Module tests: one row per case

| Suite | Case | What it proves, in one sentence |
|---|---|---|
| SPI | spi_contract | All registers and signed endpoints, truncation and masking, atomic commit, every short frame length, overlong and empty frames, reserved address, snapshot reads, and busy verdicts. |
| SPI | spi_input_voter | Single-cycle glitches on SCLK, CS, and MOSI never shift a bit or manufacture a frame, and a valid frame still commits afterward. |
| SPI | recovery_commands | Fault and motion-event interrupts clear only on a full clean read, BUSY reads drop their write, and zero-position needs disable held across the whole frame. |
| Encoder | quadrature_contract | All four stationary startup phases read zero, both directions count every edge, all four diagonal jumps fault and freeze position, and the signed wrap walks all 4096 edges each way. |
| Encoder | quadrature_input_voter | A one-tick phase blip counts nothing, and back-to-back phases at the minimum documented duration all get counted in order. |
| Timebase (x 3 divisors) | timebase_contract | Every clock of three full periods asserts CE exactly on the multiple, and reset or disable mid-interval never emits a delayed stale pulse. |
| Pulse gen (x 2 param sets) | pulse_contract | Six signed velocities hit their exact step counts within one step, reversal keeps every pulse's direction, and stop plus each async abort behaves. |
| Pulse gen | rate_demo | A low and a maximum command over the same window produce visibly different step trains, proving the rate path is alive in the trace. |
| Pulse gen (x 8 configs) | nco_old_algorithm_equivalence | Every clock matches an independent unreduced-phase model bit for bit, including resets, aborts, and mid-pulse reversals. |
| Shared engine (x 2 configs) | shared_numerical_contract | All 8 accel profiles both directions plus signed extremes match an independent trajectory and fixed-Kp model every tick, completing within 2000 clocks. |
| Shared engine (x 2 configs) | shared_cancellation_contract | A one-clock clear anywhere in a pass zeroes the command without moving the reference, and a disabled controller plans without publishing. |
| Shared engine | test_generated_plan_rom | The committed accel table equals the generator script output, so the ROM cannot drift from its source. |
| HAL | config | A pre-existing fault is acked by the config read, exactly two frames go out, and reconfiguring is a no-op. |
| HAL | move_cmd | Out-of-range targets are rejected before any frame, both signed limits encode, and enable arms while disable aborts. |

## Exact numbers where timing matters

These are the cycle-exact checks, not rounded claims. The chip runs at
10 MHz with a divide-by-10000 timebase, so one control tick is exactly 10000
clocks (1 kHz, single-cycle CE). Settling needs exact encoder equality with
the target on 4 consecutive ticks before BUSY clears.

STEP stays high and low at least 50 clocks each (5 us), DIR needs 50 clocks
of setup and 50 of hold around any toggle, and ENABLE needs 100 clocks of
setup before the first STEP; the pulse contract asserts every one of these
gaps on every edge across thousands of clocks. The rate cap is exactly 4000
steps per second, so cruise gaps measure 250000000 ps and the ceiling test
demands more than five of them back to back. The engine must finish any pass
within 2000 clocks; the cancellation sweep probes aborts at 4-clock offsets
across a 128-clock window. SPI runs mode 0 with 40 ns half-periods and is
checked at 1, 3, 6, and 9 ns phase offsets, including status MSBs that would
expose sampling on the wrong edge. Reset must span a rising clock edge or it
proves nothing, and several tests assert reset lines specifically away from
the edge.

## Input space

Sweeps are exhaustive where the space is small and seeded where it is not.
The encoder walks all 4096 edges in each direction across the signed
boundary; SPI tries every frame length from 1 to 15 plus 17, 32, 48, and 80
bit overlong frames; the planner runs all 8 accel codes at chip level and all
8 profiles times both directions in the module harness; the pulse generator
covers six signed velocities including both extremes plus a 100-vector random
run at seed 0x180DD5; the shared engine feeds randomized measured feedback
around the reference at seed 0x18051. Hand-checked edges throughout: minimum
and maximum TARGET, all-zero and impulse encoder phases, overflow at both
signed ends, reset mid-frame and mid-move, and a shaft yank of exactly 25
counts to force saturation.

## Reset and abort coverage

Reset is asserted at every phase that matters: away from the clock edge on
idle pins, mid-SPI-frame with CS held low, during both engine phases, and
mid-move with STEP high. Aborts cover dropping the motion enable for 20 ns
inside a STEP pulse, disabling between clocks, deselecting the project
mid-read, overlong and short frames, and writes that arrive while BUSY. Every
abort row ends the same way: pins at zero, no restart without a fresh TARGET,
and the interrupt surviving until a clean full-length read acknowledges it.
Sticky flags clear only then; short reads, writes, deselected frames, and
reads with a mid-frame encoder event all leave the fault latched, each with
its own test.

## Negative tests

Rejection is always checked two ways: the cause is refused and the state is
unchanged. Writes while BUSY are dropped with registers untouched; writes to
the reserved address and truncated or overlong frames commit nothing;
TARGET writes while settled-but-enabled for zero are refused; zero-position
with enable glitching anywhere inside the frame keeps both position and the
queued target; deselected or mid-frame-deselected reads return zero MISO and
never ack. Pass criteria throughout are the same pair: the right flag reads
back and the state that should not have moved did not.

## What the oracles do and do not share

No oracle reuses RTL internals, so a common-mode bug cannot hide in both.
The STEP/DIR checker replays an unreduced-phase model that keeps the original
full-unit multiplier and threshold and never reads the optimized arithmetic
constants. The shared-engine harness replays an independent integer trajectory
with its own exact brake-sum advance plus a fixed-Kp P computation, checking
only the handshake and the published numbers. The motor model answers STEP
edges with legal encoder transitions after a fixed delay and knows nothing
about planning. SPI, encoder, and timebase oracles are hand-derived
expectations written straight from the protocol: every clock of three full
divider periods, every frame length, every diagonal transition. The one
deliberate exception is the serial-sampling test, which does read hierarchy;
it exists precisely to pin the workspace-reuse ordering the black-box tests
cannot see.

## RTL versus gate-level split

Five tests reach inside the hierarchy and are skipped with GATES=yes: the
register and encoder wiring check, the write-frame freeze, the serial
reference sampling, the engine abort phases, and the synchronized-disable
zeroing. Everything else drives external pins only and runs unchanged against
the flattened netlist, including the full motor-model moves, the fault and
abort behavior, and both signed-range boundaries. The retained GDS workflow
handles netlist and PDK staging in CI; no gate-level or physical result is
implied by the local RTL runs here.

## Sim cost

The module sweep is the quick loop at 107 s wall for all 18 nodes. The chip
run is the slow one because it simulates real milliseconds at the normal
clock: 1426 s wall across 19 tests. The slowest single test is the far-target
saturation run at 540 s, then the 8-code profile sweep at 391 s (the weakest
accel code needs about 256 ms of simulated time for a 16-step move), then the
sustained one-second blockage at 262 s and the full-speed ceiling move at
148 s; everything else finishes in under half a minute. The blockage test keeps
its own filter target for iteration. Pick the module sweep for day-to-day work
and the full chip run before claiming anything.

## Each claim paired to its artifact

Curated traces live in test/waves with a matching save file per FST; open
them with gtkwave plus the name from MANIFEST.txt. Committed demo captures
with observed numbers live in docs/waves.md.

| Claim | Artifact | Observed numbers in the caption |
|---|---|---|
| SPI setup write | docs/waves demo_spi_transaction.png | MOSI carries 0xC03F, MISO idles, write lands on CS rise |
| Accel-decel shape | docs/waves demo_trapezoid_full.png | 400 steps, no cruise, spacing falls then rises |
| 4 kHz ceiling | docs/waves demo_cruise_top.png | STEP spacing locked at 250 us, command flat |
| Enable abort | docs/waves demo_enable_drop.png | STEP stops on the spot with enable, busy clears |
| Encoder fault | docs/waves demo_encoder_fault.png | double line flip halts STEP, interrupt latches until the read |
| Short-move waveform | test/waves e2e__spi_init_short_move.fst plus gtkw | 64 steps, exactly 64 STEPs, gaps shortest mid-move |
| All module claims | test/waves spi.fst, encoder.fst, timebase variants, step_dir variants, shared_controller stable and unstable | per MANIFEST.txt, 27 FST files with curated saves |
| Full chip history | test/tb.fst plus test/tb.gtkw | regenerated by every make run |

## One bug story

The write-frame freeze test exists because the chip once got this wrong. An
early version launched a queued TARGET the moment motion enable rose, even in
the middle of a write frame, so the status word shifted out by that same
frame said idle while motion had already started; the BUSY verdict and the
reality disagreed. The fix was the hold-motion-during-frame gate: a queued
launch waits until the frame completes, which makes the frame's own BUSY bit
the exact answer to whether the write landed. The test pins all three sides
of it: BUSY reads zero inside the frame, the in-frame write wins over the
queued target, and the motor lands on the new target. With the gate removed
the mid-frame assertions fail, which is the point; a suite with zero failing
tests in its history reads as untested, and this is the one that earned its
keep.
