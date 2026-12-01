# Demo waveforms

GTKWave-style captures of the behaviors that are easiest to show. Each shot
keeps the minimum traces that still explain what is happening. Regenerate
with `python3 scripts/render_demo_waves.py --regen` (re-runs the short
`test/demo_waves.py` sims, then replots with matplotlib).

## SPI setup while disabled

Three frames: PLAN write, TARGET queued while motion is off, status read.
Commits land on CS rise.

![SPI setup](images/demo_spi_transaction.png)

## 400-step triangle: STEP gaps shrink, then grow

Accel-only profile with no cruise, so the pulse spacing falls to a 250 us
minimum and rises again. `vel_cmd` is the P-stage command driving STEP.

![trapezoid full move](images/demo_trapezoid_full.png)

Zoomed to the fastest 8 STEPs. The first gap is 1999 us, the peak gap is
250 us.

![trapezoid peak zoom](images/demo_trapezoid_peak.png)

## 1200-step move: flat 4 kHz cruise top

Middle of the cruise: constant 250 us spacing with `vel_cmd` saturated flat.

![cruise top](images/demo_cruise_top.png)

## Enable falls mid-ramp: STEP stops, move aborts

Pins are inhibited combinationally. The abort latches INT until a status
read acknowledges it.

![enable drop](images/demo_enable_drop.png)

## Illegal encoder jump latches a fault

Legal one-bit quadrature cycle, then a diagonal two-bit jump. INT is held
until a status read acks it.

![encoder fault](images/demo_encoder_fault.png)
