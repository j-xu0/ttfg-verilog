# Demo waveforms

GTKWave-style captures of the behaviors that are easiest to show. Each shot
keeps the minimum traces that still explain what is happening. Regenerate
with `python3 scripts/render_demo_waves.py --regen` (re-runs the short
`test/demo_waves.py` sims, then replots with matplotlib).

## SPI transaction

One PLAN write frame. Bit values are labeled at the SCLK edge that captures
each one, MSB first: `1100000000111111` = 0xC03F. The write commits on the
CS rise. MISO returns the status word, all zeros here (idle, no faults).

![SPI transaction](images/demo_spi_transaction.png)

## Full movement profile

400-step triangle with no cruise, so the STEP spacing falls to a 250 us
minimum and rises again. `vel_cmd` is the P-stage command driving STEP.

![Full movement profile](images/demo_trapezoid_full.png)

## flat 4 kHz max speed cruise

Middle of a 1200-step move: constant 250 us spacing with `vel_cmd`
saturated flat.

![flat 4 kHz max speed cruise](images/demo_cruise_top.png)

## Enable deasserted mid-movement

Pins are inhibited combinationally and STEP stops at once. The abort latches
INT until a status read acknowledges it.

![Enable deasserted mid-movement](images/demo_enable_drop.png)

## Illegal encode transition

Both encoder lines flip in the same instant mid-move, a diagonal jump no
legal rotation can produce. STEP stops immediately and INT latches until a
status read acks it.

![Illegal encode transition](images/demo_encoder_fault.png)
