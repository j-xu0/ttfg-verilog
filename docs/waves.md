# Waveforms

Short demo captures, taken with real GTKWave. To remake them, stage shots with python3 scripts/gen_demo_shots.py and capture per docs/shots.md.

## SPI Transaction

One PLAN write, bits labeled MSB first. The write commits on the CS rise.
MISO returns the status word, zeros here.

![SPI Transaction](waves/demo_spi_transaction.png)

## Full Movement Profile

400 steps, no cruise. STEP spacing shrinks to 250 us and grows again.
vel_cmd is the command driving STEP.

![Full Movement Profile](waves/demo_trapezoid_full.png)

## Flat 4 kHz Max Speed Cruise

Middle of a 1200 step move. Spacing stays at 250 us, vel_cmd stays flat.

![Flat 4 kHz Max Speed Cruise](waves/demo_cruise_top.png)

## Enable Deasserted Mid-Movement

Pins go quiet at once and STEP stops. The abort holds INT until a status
read.

![Enable Deasserted Mid-Movement](waves/demo_enable_drop.png)

## Illegal Encode Transition

Both encoder lines flip at the same instant. STEP stops and INT latches
until a status read.

![Illegal Encode Transition](waves/demo_encoder_fault.png)
