# Waveforms

Real GTKWave captures from the demo sims. To retake any of them, follow experiments/shots.md.

## SPI Transaction

One PLAN write. MOSI carries 0xC03F, MISO idles, and the write lands when CS rises.

![SPI Transaction](waves/demo_spi_transaction.png)

## Full Movement Profile

400 steps with no cruise. STEP starts slow, packs tight in the middle, then spreads back out. The command underneath ramps up and back down.

![Full Movement Profile](waves/demo_trapezoid_full.png)

## Flat 4 kHz Max Speed Cruise

Middle of a long move. STEP spacing stays locked at 250 us while the command sits flat.

![Flat 4 kHz Max Speed Cruise](waves/demo_cruise_top.png)

## Enable Deasserted Mid-Movement

Enable drops mid ramp. STEP stops on the spot and busy clears with it.

![Enable Deasserted Mid-Movement](waves/demo_enable_drop.png)

## Illegal Encode Transition

Both encoder lines flip at once, which no real rotation can do. STEP stops and the interrupt latches until a status read clears it.

![Illegal Encode Transition](waves/demo_encoder_fault.png)
