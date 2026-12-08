# TinyStep (`tt_um_j_xu0_stepper`) Chip Overview

## How it works

TinyStep is a closed-loop stepper motor servo on a single 1x1 Tiny Tapeout (GF180) tile. A host MCU writes absolute target positions over SPI, and the chip drives an external stepper driver toward them using quadrature encoder feedback.

Each 1 kHz tick compares the measured shaft position against a trapezoidal reference trajectory and corrects the error with fixed-gain proportional feedback, output as STEP/DIR/ENABLE pulses. A hardware motion-enable input, encoder fault detection, and a level-sensitive interrupt cover safety and status.

---

## Block Diagram

![High-Level Block Diagram](High-Level-Block-Diagram.png)

---

## Pinout

All unused output pins are tied low (`0`), and all bidirectional pins (`uio[7:0]`) are unused inputs.

### System Pins

| Pin | Direction | Description |
| --- | --- | --- |
| `clk` | Input | 10 MHz system clock |
| `rst_n` | Input | Active-low reset (hold low across at least one rising `clk` edge) |
| `ena` | Input | Tiny Tapeout project select / enable |

### Dedicated Inputs (`ui_in`)

| Pin | Signal Name | Description |
| --- | --- | --- |
| `ui_in[0]` | `SPI SCLK` | SPI clock (Mode 0: CPOL=0, CPHA=0; oversampled at 10 MHz) |
| `ui_in[1]` | `SPI CS_n` | Active-low SPI chip select |
| `ui_in[2]` | `SPI MOSI` | SPI master-out, slave-in (16-bit MSB-first frames) |
| `ui_in[3]` | `Encoder A` | Quadrature encoder channel A |
| `ui_in[4]` | `Encoder B` | Quadrature encoder channel B |
| `ui_in[5]` | `Motion enable` | Active-high hardware motion enable; pulling low immediately inhibits motor outputs |
| `ui_in[6]` | *(unused)* | — |
| `ui_in[7]` | *(unused)* | — |

### Dedicated Outputs (`uo_out`)

| Pin | Signal Name | Description |
| --- | --- | --- |
| `uo_out[0]` | `STEP` | Step pulse output to external stepper driver |
| `uo_out[1]` | `DIR` | Direction output (1 means positive, 0 means negative) |
| `uo_out[2]` | `ENABLE` | Logical active-high driver enable output |
| `uo_out[3]` | `Interrupt` | Level-sensitive interrupt; see Host Interface below |
| `uo_out[4]` | *(unused)* | Driven `0` |
| `uo_out[5]` | *(unused)* | Driven `0` |
| `uo_out[6]` | `SPI MISO` | SPI master-in, slave-out (driven `0` when idle or deselected) |
| `uo_out[7]` | *(unused)* | Driven `0` |

### Bidirectional Pins (`uio`)

| Pins | Direction | Description |
| --- | --- | --- |
| `uio[7:0]` | Input (unused) | — |

---

## High-Level How the Chip Works

### Host Interface (`stepper_spi`)
The host MCU communicates with the chip using 16-bit, MSB-first SPI Mode 0 frames (`{write, addr[1:0], payload[12:0]}`), oversampled and majority-voted in the 10 MHz clock domain.

The register set is small. Addr 0 holds the signed 13-bit `TARGET` position from -4096 to +4095, and writing it arms a move. Addr 1 is reserved and ignored. Addr 2 holds the 3-bit `PLAN` acceleration code from 0 to 7. A special write of `0xE000` with motion enable held low issues `ZERO_POSITION`, resetting encoder position and `TARGET` to 0.

Every SPI frame shifts out a 16-bit status snapshot captured at `CS_n` assertion: `{0, BUSY, AT_TARGET, 11'b0, RANGE_FAULT, ENCODER_FAULT}`. If `BUSY` is 1, any write in that frame is dropped so configuration stays stable during motion.

`uo_out[3]` latches high whenever a move finishes or aborts, or a fault occurs. A complete 16-bit SPI read (`write = 0`) returns the status word and clears both latched faults and the interrupt when `CS_n` rises, unless a new event arrives during the frame.

### Position Feedback and Fault Detection (`quadrature_decoder` + Top Level)
`quadrature_decoder` synchronizes and majority-votes `Encoder A` and `Encoder B`, counting every valid edge (x4 decoding) into a signed 13-bit position counter from -4096 to +4095.

If both A and B change simultaneously, which is an illegal quadrature transition, `encoder_fault` latches. The top level watches for signed wrap across -4096/+4095 and latches `range_fault`, so the controller halts instead of executing a full-range wraparound correction.

Either fault, a low motion enable (`ui_in[5]`), deselection (`ena = 0`), or reset immediately inhibits motor outputs and aborts the active move. A fresh `TARGET` write is required to move again after recovery.

### 1 kHz Control Loop (`control_timebase` + `shared_motion_controller`)
`control_timebase` divides the 10 MHz clock by 10,000 to produce a single-cycle 1 kHz clock enable (`control_ce`). On each accepted 1 kHz tick, `shared_motion_controller` runs two stages in Q11 fixed-point format.

First, proportional feedback (`pi_p_controller`) takes the integer position error (`reference_position[23:11] - measured_position`), clamps it to ±32 counts, scales by Kp = 0.25 steps/tick per count (a left shift by 9 in Q11), and clamps the resulting velocity command to ±8191 (±4,000 steps/s).

Then the bit-serial trapezoidal planner (`motion_engine`) advances `reference_position` by the current velocity and updates speed using the selected acceleration from `plan_lut.vh`. It maintains an exact incremental stopping distance (`S(s) = s + S(s - a)`) using a compact bit-serial ALU with no hardware multiplier or divider, accelerating up to the fixed `vmax` ceiling and mirroring deceleration so the reference lands exactly on `TARGET` without overshoot.

### Step Pulse Generation (`step_dir_generator`)
`step_dir_generator` is a single-clock DDS (direct digital synthesis) pulse generator driven by the signed Q11 velocity command. It converts the commanded step rate into STEP, DIR, and ENABLE signals. At 10 MHz, STEP stays high and low at least 5 µs (50 cycles) each, DIR needs 5 µs of setup and 5 µs of hold, and ENABLE needs 10 µs of setup before STEP.

When reversing direction, the generator finishes any active pulse, waits DIR hold time, toggles DIR, and waits DIR setup time before stepping again.

### Settling and Disturbance Recovery
Once the planner finishes at `TARGET`, the top-level state machine requires exact encoder equality (`position == target`) for 4 consecutive 1 kHz ticks before clearing `BUSY`, asserting `AT_TARGET`, and dropping `ENABLE`. There is no idle holding torque. While still armed and enabled, if an external disturbance pushes the shaft away from `TARGET`, `AT_TARGET` clears and the P controller automatically reactivates to pull the motor back to the target.

---

## How to test

Run the commands in `test/README.md`. Module tests cover arithmetic, trajectories, pulse timing, command framing, and feedback decoding. Port-level integration tests exercise a simulated motor with missed steps, reverse commands, shaft disturbance, settling, busy write drops, abort/reset, and both signed-range boundaries.

The register-wiring test relies on RTL hierarchy and is skipped for flattened gate-level simulation, while the port-level tests remain enabled.

---

## External hardware

Use an SPI master and a quadrature encoder or logic source for interface tests. Driving a physical motor requires an external power driver for winding commutation and current limiting, since Tiny Tapeout output pins carry logic signals only.

Before connecting hardware, confirm the selected GF180 board's electrical limits and external-driver polarity, and verify the configurable timing and encoder scaling against the chosen hardware before operating a motor. Driver `ENABLE` drops after settling, so this implementation does not maintain holding torque while idle.

## Project schedule and contributions

This table lists planned milestones and who owned what.

The build follows [ECE298A Stepper Driver Proposal](../ECE298A%20Stepper%20Driver%20Proposal.pdf) and [ECE298A Stepper Motor Driver Project Proposal](../ECE298A%20Stepper%20Motor%20Driver%20Project%20Proposal.pdf).

| Week | Milestone |
| --- | --- |
| Oct 1 | Proposal agreed in root proposals above |
| Oct 18 | First RTL with encoder, planner, SPI and timebase in src and test README |
| Oct 20 | Closed loop integration from SPI target to STEP pulses in project top with closed loop tests |
| Nov 17 | One tile fit with P-only control in area notes and shared controller (scope moved from PI with feedforward to P-only fixed gain to fit one tile) |
| Nov 26 | Hardening with clean GDS and precheck in CI run 44132561693 with SDF gate sim |
| Dec 1 | Submission package with overview, waves and proof in info, waves and BIBO proof |

| Name | Block owned |
| --- | --- |
| Nick | Quadrature decoder and encoder fault checks, trapezoidal planner and shared controller, Q11 retarget and P-only area closure for one tile fit, SPI status word and interrupt pin, portable C HAL, SDF gate sim and toggle coverage, stability proof and block diagram, chip overview and demo waves |
| Jason | SPI registers and framing, control timebase, closed loop integration from target to STEP pulses, STEP timing and fault recovery with settling, motion disable latch and deselected frame abort, async input hardening with majority voting, blockage recovery test and docs move |

---

## Limitations

- When a move finishes, the enable output turns off after arrival is confirmed, because the design does not provide holding torque while idle. While the outputs are disabled, gravity or vibration can move the shaft without any correction, so motion does not resume until the host writes a new target.
- Correction relies on proportional control with a fixed gain of 0.25 steps per tick per count, although a constant pull such as gravity needs sustained effort to cancel fully. Since there is neither integral action nor a feedforward path, a steady load leaves a lasting offset that proportional effort alone cannot remove.
- Output pins provide logic signals for step, direction, and enable, but all motor current must come from a separate driver board that handles switching and protection. Because polarity, pulse timing, encoder wiring, and scale differ between hardware choices, those settings must be checked against the connected motor and driver before operation.
- Position uses signed 13 bit values from negative 4096 through positive 4095 for both the requested target and the measured encoder count. If motion would cross that boundary, the controller reports a range fault and stops, since it does not continue counting into a following turn.
- Loop behavior cannot be tuned at run time, because gain, filtering, and update rate are set in hardware and address 1 remains reserved. We only support positional commands, so velocity or torque cannot be commanded directly from the host. Any write that arrives during motion is ignored until the current move completes or stops on a fault.
- Trajectory choice is limited, since the plan register selects among eight acceleration settings while top speed stays fixed. Each command moves directly to a single target, unless a fault stops it early, so the next move cannot begin until the present one has finished.
- Step pulses are capped at 4000 per second, and requests that exceed the pulse timing are dropped rather than delayed. As position is recomputed at 1000 updates per second with fixed point math, very small or very slow moves lose detail to rounding.
- Local tests exercise logic behavior with a simulated motor and encoder, yet they cannot confirm timing, power, or layout results for the fabricated part. Motor behavior, driver compatibility, and supply limits stay unverified until the design is checked on physical hardware.
