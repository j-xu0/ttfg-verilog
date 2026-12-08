# Test evidence: what passes and what it proves

We ran everything below as of tapeout.

## Headline counts

| Suite | Tests | Passing |
|---|---|---|
| Module: SPI framing | 3 cocotb cases, 1 pytest node | 3 / 3 |
| Module: quadrature decoder | 2 cocotb cases, 1 pytest node | 2 / 2 |
| Module: clock-enable divider | 1 cocotb case across 3 divisors, 3 pytest nodes | 3 / 3 |
| Module: STEP/DIR pulse generator | pulse contract across 2 param sets, rate demo, old-algorithm equivalence across 8 configs, 10 pytest nodes | 12 / 12 |
| Module: shared engine + P control | 2 cocotb cases across 2 configs plus ROM check, 3 pytest nodes | 5 / 5 |
| Module sweep total | 18 pytest nodes | 18 / 18, 107 s wall |
| Chip integration | 19 cocotb tests | 19 / 19, 1426 s wall |
| Host HAL | 2 binaries, config + move_cmd | 2 / 2 |
| Toggle coverage (informational, never gates) | whole-design FST rollup | 94 percent after excluding unreachable phantom bits |

## How to rerun

- python -m pytest test/test_spi.py test/test_encoder.py test/test_timebase.py test/test_step_dir.py test/test_shared_controller.py -q
- make -C test -B
- make -C test -B GATES=yes (needs the hardened netlist at test/gate_level_netlist.v plus PDK_ROOT)
- make -C test COCOTB_TEST_FILTER=sustained_motor_blockage_and_release
- cmake -S hal -B hal/build, then ctest --test-dir hal/build
- python3 scripts/coverage.py test/tb.fst

## Chip integration: one row per test

| Test | What it proves, in one sentence |
|---|---|
| ports_status_and_reset | Idle pins sit at zero, config writes while disabled move nothing, and reset away from a clock edge clears a latched fault at once. |
| rtl_register_and_encoder_integration | Internal wiring matches the pin behavior: TARGET and PLAN land in the right registers, short frames are ignored, and four legal counts read back as position 4. |
| closed_loop_moves_and_disturbance | When a step is dropped the loop corrects it, a write whose own status word says BUSY changes nothing, and a shaft yank after settling restarts the loop and returns to target. |
| sustained_motor_blockage_and_release | While the shaft stays held for a full second during a 0 to 1200 to 0 trip, the chip keeps reporting BUSY without faulting, then recovers to the original target with no new command. |
| write_frame_freezes_queued_launch | Targets queued while disabled cannot start inside a later write frame, so that frame's own BUSY bit is the exact write verdict. |
| motion_abort_and_fault | Dropping enable mid-move stops the pins and needs a fresh TARGET to restart, and an illegal encoder transition latches a fault that halts output. |
| subcycle_disable_during_step | A 20 ns enable low between clocks kills STEP inside the high pulse and the aborted move emits exactly one STEP total. |
| absolute_encoder_range_fault | Crossing plus 4095 to minus 4096 wraps the counter and latches the range fault, while the negative endpoint itself stays legal. |
| full_speed_and_default_limits | A long move cruises at exactly the 4 kHz ceiling and the weakest PLAN code still steps correctly through planning, feedback, and real encoder counts. |
| serial_reference_sampling | The P stage snapshots the finished reference before the planner reuses the workspace, checked cycle by cycle against a hand-derived command value. |
| shared_engine_abort_phases | Disable and reset during either engine phase clear the pins within a nanosecond and leave no restart without a fresh TARGET. |
| spi_init_short_move | Three setup writes while disabled followed by a 64-step move produce a pure accel-decel profile with no cruise and one STEP per step. |
| fault_acknowledge_and_zero_position | Short reads and writes cannot acknowledge a fault, the four legal counts survive the ack, and zero is rejected while enabled even when settled. |
| zero_position_requires_synchronized_disable | Zeroing needs enable low from the sampled CS assertion through commit. When enable moves at any point inside the frame, the write is rejected. |
| deselected_spi_cannot_acknowledge_fault | Frames started while deselected, or deselected mid-read and reselected, drive zero MISO and never clear the fault or interrupt. |
| encoder_event_during_read_preserves_fault | A new encoder event inside a status read makes that read stale, so the fault and interrupt survive it. |
| zero_cancels_disabled_target | When zeroing runs while disabled it wipes a queued target, so the next enable moves nothing. |
| plan_profile_sweep | All 8 PLAN accel codes complete a 16-step move at chip level, covering the accel-table select the module tests cannot reach. |
| far_targets_and_saturation | A 25-count shaft yank mid-move saturates the P stage and the loop still corrects back, then both far signed targets land exactly. |

RTL-only rows (register integration, write-frame freeze, serial sampling,
engine abort phases, synchronized-disable zeroing) probe hierarchy internals
and are skipped with GATES=yes. Every other row is pins-only and runs against
the flattened netlist too.

## Module tests: one row per case

| Suite | Case | What it proves, in one sentence |
|---|---|---|
| SPI | spi_contract | All registers and signed endpoints, truncation and masking, atomic commit, every short frame length, overlong and empty frames, reserved address, snapshot reads, and busy verdicts. |
| SPI | spi_input_voter | Single-cycle glitches on SCLK, CS, and MOSI never shift a bit or manufacture a frame, and a valid frame still commits afterward. |
| SPI | recovery_commands | Fault and motion-event interrupts clear only on a full clean read, BUSY reads drop their write, and zero-position needs disable held across the whole frame. |
| Encoder | quadrature_contract | All four stationary startup phases read zero, both directions count every edge, all four diagonal jumps fault and freeze position, and the signed wrap walks all 4096 edges each way. |
| Encoder | quadrature_input_voter | A single-tick phase blip counts nothing, while back-to-back phases at the minimum documented duration all get counted in order. |
| Timebase (x 3 divisors) | timebase_contract | Every clock of three full periods asserts CE exactly on the multiple, and reset or disable mid-interval never emits a delayed stale pulse. |
| Pulse gen (x 2 param sets) | pulse_contract | Six signed velocities hit their exact step counts within one step, reversal keeps every pulse's direction, and stop plus each async abort behaves. |
| Pulse gen | rate_demo | A low and a maximum command over the same window produce visibly different step trains, proving the rate path is alive in the trace. |
| Pulse gen (x 8 configs) | nco_old_algorithm_equivalence | Each simulated clock matches an independent unreduced-phase model bit for bit, including resets, aborts, and mid-pulse reversals. |
| Shared engine (x 2 configs) | shared_numerical_contract | Each of the 8 accel profiles in both directions plus the signed extremes matches an independent trajectory and fixed-Kp model every tick, completing within 2000 clocks. |
| Shared engine (x 2 configs) | shared_cancellation_contract | A one-clock clear anywhere in a pass zeroes the command without moving the reference, and a disabled controller plans without publishing. |
| Shared engine | test_generated_plan_rom | The committed accel table equals the generator script output, so the ROM cannot drift from its source. |
| HAL | config | A pre-existing fault is acked by the config read, exactly two frames go out, and reconfiguring is a no-op. |
| HAL | move_cmd | Out-of-range targets are rejected before any frame, both signed limits encode, and enable arms while disable aborts. |

## Exact numbers where timing matters

The chip runs at 10 MHz with a divide-by-10000 timebase, so each 1 kHz
tick is exactly 10000 clocks and settling needs 4 consecutive ticks of exact
equality. STEP holds 50 clocks high and low, DIR needs 50 of setup with 50
of hold, and ENABLE needs 100 of setup. The rate cap is exactly 4000 steps
per second, so cruise gaps measure 250000000 ps. The engine must finish any
pass within 2000 clocks. SPI runs mode 0 with 40 ns half-periods checked at
1, 3, 6, and 9 ns offsets. Reset must span a rising clock edge.

## Input space

We sweep small spaces exhaustively and seed the large ones: all 4096
encoder edges each way, every SPI frame length from 1 to 15 plus overlong
frames, all 8 accel codes at chip level, six pulse velocities plus a
100-vector seeded random run, and seeded random feedback around the
reference. Hand-checked edges include min and max target, overflow at both
signed ends, reset mid-frame and mid-move, and a 25-count shaft yank.

## Reset and abort coverage

We assert reset away from the clock edge, mid-frame, during both engine
phases, and mid-move with STEP high. Aborts cover sub-pulse enable drops,
mid-read deselect, short and overlong frames, and writes while BUSY. Every
abort ends with pins at zero, no restart without a fresh target, and the
interrupt surviving until a clean full-length read.

## Negative tests

Every rejection is checked two ways: the cause is refused and the state is
unchanged. BUSY writes, reserved and truncated frames, enabled
zero-position, and deselected reads all leave registers, position, and
latched faults untouched while the right flag reads back.

## What the oracles do and do not share

No oracle reuses RTL internals. The STEP checker replays an independent
unreduced-phase model, the engine harness replays its own trajectory and
fixed-Kp computation, and the SPI, encoder, and timebase expectations are
hand-derived from the protocol. Only the serial-sampling test reads
hierarchy, to pin the workspace ordering nothing else can see.

## RTL versus gate-level split

Five tests read hierarchy internals and stay skipped with GATES=yes:
register wiring, write-frame freeze, serial sampling, engine abort phases,
and synchronized-disable zeroing. Everything else is pins-only and runs
against the flattened netlist.

## Sim cost

The module sweep finishes in 107 s wall. The chip run takes 1426 s because
it simulates real milliseconds at full clock, with the far-target run
slowest at 540 s and the profile sweep next at 391 s. We iterate on the
module sweep and run the full chip suite before claiming anything.

## Each claim paired to its artifact

Curated traces live in test/waves with a matching save file per FST. We
open them with gtkwave plus the name from MANIFEST.txt. Committed demo
captures with observed numbers live in docs/waves.md.

| Claim | Artifact | Observed numbers in the caption |
|---|---|---|
| SPI setup write | docs/waves demo_spi_transaction.png | MOSI carries 0xC03F while MISO idles, and the write lands on CS rise |
| Accel-decel shape | docs/waves demo_trapezoid_full.png | 400 steps run with no cruise while spacing falls then rises |
| 4 kHz ceiling | docs/waves demo_cruise_top.png | STEP spacing stays locked at 250 us with the command flat |
| Enable abort | docs/waves demo_enable_drop.png | STEP stops on the spot with enable and busy clears |
| Encoder fault | docs/waves demo_encoder_fault.png | A double line flip halts STEP and the interrupt latches until the read |
| Short-move waveform | test/waves e2e__spi_init_short_move.fst plus gtkw | 64 steps produce exactly 64 STEPs with gaps shortest mid-move |
| All module claims | test/waves spi.fst, encoder.fst, timebase variants, step_dir variants, shared_controller stable and unstable | The set holds 27 FST files with curated saves, as listed in MANIFEST.txt |
| Full chip history | test/tb.fst plus test/tb.gtkw | Every make run regenerates this pair |

## One bug story

The write-frame freeze test exists because the chip once got this wrong. An
early version launched a queued target the moment motion enable rose, even
in the middle of a write frame, so the status word shifted out by that same
frame said idle while motion had already started. The BUSY verdict disagreed
with what the pins were doing. The fix was a hold-motion-during-frame gate.
A queued launch now waits until the frame completes, which makes the frame's
own BUSY bit the exact answer to whether the write landed. The test pins all
three sides of it, since BUSY reads zero inside the frame, the in-frame
write wins over the queued target, and the motor lands on the new target.
With the gate removed, the mid-frame assertions fail, which is exactly the
point. A suite with zero failing tests in its history reads as untested,
and this test is the one that proved the suite can catch a real bug.
