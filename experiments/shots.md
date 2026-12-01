# Demo screenshot shots

Staged files for capturing the docs waveforms with real GTKWave. Build them
with python3 scripts/gen_demo_shots.py from the repo root. That runs the five
short sims and writes test/waves/demo-*.fst next to experiments/shots/demo-* files.

Open each shot from experiments/shots, for example:

    gtkwave ../../test/waves/demo-spi.fst demo-spi.gtkw -S demo-spi.tcl

The save file inserts the signals at 1600x900. The tcl script zooms to the
framing below and drops the primary marker on the event. Then screenshot the
wave pane and save over the docs/waves png named in each section.

Signal names come from the demo aliases in test/tb.v: cs_n is ui_in 1, sclk
is ui_in 0, mosi is ui_in 2, enc_a and enc_b are ui_in 3 and 4, m_en is ui_in
5, step is uo_out 0, irq is uo_out 3, miso is uo_out 6.

SPI Transaction -> docs/waves/demo_spi_transaction.png

One PLAN write: cs_n, sclk, mosi, miso. The marker sits on the CS rise
where the write commits. MOSI reads 1100000000111111 left to right, which
is 0xC03F. MISO idles because the status word is zero while disabled.
Range 0 to 43.7 us.

Full Movement Profile -> docs/waves/demo_trapezoid_full.png

400 steps, no cruise: step plus velocity_command. The marker sits on the
fastest STEP pair, 44.1 ms. Range 5.1 to 151.2 ms. Before screenshotting,
right click velocity_command, Data Format, Analog Step.

Flat 4 kHz Max Speed Cruise -> docs/waves/demo_cruise_top.png

Middle of a 1200 step move: step plus velocity_command with the same
analog step setting as above. Spacing holds at 250 us. Range 113.1 to
129.1 ms.

Enable Deasserted Mid-Movement -> docs/waves/demo_enable_drop.png

m_en, step, busy. Enable falls at the marker, 16.0 ms, and STEP stops at
once. Busy clears with it. Range 10.0 to 19.0 ms.

Illegal Encode Transition -> docs/waves/demo_encoder_fault.png

enc_a, enc_b, step, irq. Both encoder lines flip at the marker, 13.9 ms.
No STEP rises after it, and INT stays up until a status read. Range 7.9
to 17.9 ms.
