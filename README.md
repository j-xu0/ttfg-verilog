![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# TinyStep: SPI Stepper Servo (GF180)

TinyStep is a closed-loop stepper motor servo on a single 1x1 Tiny Tapeout (GF180) tile. A host MCU writes absolute target positions over SPI, and the chip drives an external stepper driver toward them using quadrature encoder feedback.

Each 1 kHz tick compares the measured shaft position against a trapezoidal reference trajectory and corrects the error with fixed-gain proportional feedback, output as STEP/DIR/ENABLE pulses. A hardware motion-enable input, encoder fault detection, and a level-sensitive interrupt cover safety and status.

![Block diagram](docs/High-Level-Block-Diagram.png)

More docs are at:
- [Chip overview, pinout, and how it works](docs/info.md)
- [Stability proof](docs/ECE298A-BIBO-proof.pdf)
- [Demo waveforms](docs/waves.md)
- [ECE298A Stepper Driver Proposal](ECE298A%20Stepper%20Driver%20Proposal.pdf)
- [ECE298A Stepper Motor Driver Project Proposal](ECE298A%20Stepper%20Motor%20Driver%20Project%20Proposal.pdf)
