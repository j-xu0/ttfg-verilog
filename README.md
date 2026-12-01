![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# TinyStep: SPI Stepper Servo (GF180)

TinyStep is a closed-loop stepper motor servo on a single 1x1 Tiny Tapeout (GF180) tile. A host MCU writes absolute target positions over SPI, and the chip drives an external stepper driver toward them using quadrature encoder feedback.

Each 1 kHz tick compares the measured shaft position against a trapezoidal reference trajectory and corrects the error with fixed-gain proportional feedback, output as STEP/DIR/ENABLE pulses. A hardware motion-enable input, encoder fault detection, and a level-sensitive interrupt cover safety and status.

- [Chip overview, pinout, and how it works](docs/info.md) — start here
- [Motion-control contract](experiments/docs/motion-planning.md)
- [Area budget and rejected alternatives](experiments/docs/area.md)
- [Running the tests](test/README.md)

Top module: `tt_um_j_xu0_stepper`, 10 MHz system clock.
