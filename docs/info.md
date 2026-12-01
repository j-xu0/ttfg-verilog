# TinyStep (`tt_um_j_xu0_stepper`) Chip Overview

## How it works

TinyStep (`tt_um_j_xu0_stepper`) is a closed-loop stepper motor servo controller designed for a single 1x1 Tiny Tapeout (GF180) tile running at a 10 MHz system clock.

An external host microcontroller commands absolute target positions over SPI (Mode 0) and selects an acceleration profile. The chip reads real-time shaft position from an incremental quadrature encoder with x4 decoding, plans a symmetric trapezoidal velocity trajectory at 1 kHz, applies closed-loop proportional (P) position feedback, and outputs STEP/DIR/ENABLE pulses to an external stepper motor driver IC.

It tracks signed 13-bit absolute coordinates from -4096 to +4095 steps, where one step is one STEP pulse and one x4 quadrature count. Maximum speed is fixed at about 4,000 steps/s (Q11 8191, or 3.9995 steps/ms), with eight selectable acceleration profiles in `PLAN[2:0]`. A 1 kHz control loop applies fixed-gain proportional feedback at Kp = 0.25 steps/tick per count (250 steps/s per count) to correct missed steps and external disturbances. Safety and fault handling come from a hardware motion-enable inhibit on `ui_in[5]`, detection of invalid quadrature transitions, signed-range overflow protection, and a level-sensitive interrupt output on `uo_out[3]`.

---

## Block Diagram

The rendered block diagram is also available as [High-Level-Block-Diagram.pdf](High-Level-Block-Diagram.pdf).

```text
                                 +-------------------------------------------------------------+
                                 |                tt_um_j_xu0_stepper (10 MHz)                 |
                                 |                                                             |
 SPI SCLK  (ui_in[0]) ---------->|  +------------------+                                       |
 SPI CS_n  (ui_in[1]) ---------->|  |   stepper_spi    |--- target[12:0], plan[2:0]            |
 SPI MOSI  (ui_in[2]) ---------->|  | (Mode-0 16-bit)  |--- target_write_pulse,                |
 SPI MISO  (uo_out[6]) <---------|  |                  |    fault_clear_pulse,                 |
 Interrupt (uo_out[3]) <---------|  +------------------+    zero_position_pulse                |
                                 |        ^     |                                              |
                                 |        |     v (busy, at_target, fault_code, events)        |
                                 |  +----------------------------------------------+           |
 Motion En (ui_in[5]) ---------->|  |   Top-Level Motion State & Safety Interlock  |           |
                                 |  |  (enable sync, range fault, settle counter)  |           |
                                 |  +----------------------------------------------+           |
                                 |        |               ^                |                   |
                                 |        | run_allowed   | position[12:0] | active, launch    |
                                 |        v               |                v                   |
                                 |  +------------------+  |   +---------------------------+    |
                                 |  | control_timebase |  |   | shared_motion_controller  |    |
                                 |  |  (10 MHz -> 1kHz)|--+-->|  +---------------------+  |    |
                                 |  +------------------+  |   |  |    motion_engine    |  |    |
                                 |                        |   |  | (bit-serial Q11     |  |    |
                                 |  +------------------+  |   |  |  trapezoidal plan)  |  |    |
 Encoder A (ui_in[3]) ---------->|  |    quadrature    |--+-->|  +----------+----------+  |    |
 Encoder B (ui_in[4]) ---------->|  |     decoder      |  |   |             | ref_pos     |    |
                                 |  |  (x4, 13-bit)    |  |   |             v             |    |
                                 |  +------------------+  |   |  +---------------------+  |    |
                                 |                        |   |  |   pi_p_controller   |  |    |
                                 |                        |   |  | (fixed-Kp P stage)  |  |    |
                                 |                        |   |  +----------+----------+  |    |
                                 |                        |   +-------------|-------------+    |
                                 |                        |                 | velocity_cmd     |
                                 |                        |                 v                  |
                                 |                        |   +---------------------------+    |
                                 |                        |   |    step_dir_generator     |--->| STEP   (uo_out[0])
                                 |                        +---| (DDS pulse gen + timing   |--->| DIR    (uo_out[1])
                                 |                            |  setup/hold interlocks)   |--->| ENABLE (uo_out[2])
                                 |                            +---------------------------+    |
                                 +-------------------------------------------------------------+
```

---

## Pinout

All unused output pins are tied low (`0`), and all bidirectional pins (`uio[7:0]`) are unused inputs (`uio_oe = 8'h00`, `uio_out = 8'h00`).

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
| `uio[7:0]` | Input (unused) | All `uio_oe` bits are `0`; all `uio_out` bits are `0` |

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

## How to test

Run the commands in `test/README.md`. Module tests cover arithmetic, trajectories,
pulse timing, command framing, and feedback decoding. Port-level integration tests
exercise a simulated motor with missed steps, reverse commands, shaft disturbance,
settling, busy write drops, abort/reset, and both signed-range boundaries. The
register-wiring test uses RTL hierarchy and is skipped for flattened gate-level
simulation; the port-level tests remain enabled.

## External hardware

Use an SPI master and a quadrature encoder or logic source for interface tests.
The final motor requires an external power driver for winding commutation and
current limiting. Tiny Tapeout output pins carry logic signals only. Confirm the
selected GF180 board's electrical limits and external-driver polarity before
connecting hardware. Verify the configurable timing and encoder scaling against
the chosen hardware before operating a motor. Driver ENABLE drops after settling,
so this implementation does not maintain holding torque while idle.
