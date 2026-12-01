![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# TinyStep: SPI Stepper Servo (GF180)

TinyStep is a closed-loop stepper motor servo on a single 1x1 Tiny Tapeout (GF180) tile. A host MCU writes absolute target positions over SPI, and the chip drives an external stepper driver toward them using quadrature encoder feedback.

Each 1 kHz tick compares the measured shaft position against a trapezoidal reference trajectory and corrects the error with fixed-gain proportional feedback, output as STEP/DIR/ENABLE pulses. A hardware motion-enable input, encoder fault detection, and a level-sensitive interrupt cover safety and status.

- [Chip overview, pinout, and how it works](docs/info.md)
- [Stability proof](docs/ECE298A-BIBO-proof.pdf)
- [Demo waveforms](docs/waves.md)
![Block diagram](docs/High-Level-Block-Diagram.png)

Top module: `tt_um_j_xu0_stepper`, 10 MHz system clock.

**The mandatory allocation is 1x1 and the current tip meets it.** The fit uses
the P-only fixed-Kp restriction set: no velocity feedforward, fixed Kp (former
code 1), and a fixed 8191 velocity ceiling. The earlier 58,175 um² design needed
those cuts; the full ledger, measurement caveats and the list of approaches that
were measured and rejected are in [the area budget](experiments/docs/area.md).

The open PR stack is not merge-ready: #8 is a draft, the tip branch has no PR, and
only the tip may claim 1x1 fit. Trim the area-history PR last.

With Python, Icarus Verilog, and make installed, run from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
python -m pytest test/test_spi.py test/test_encoder.py test/test_timebase.py test/test_step_dir.py test/test_shared_controller.py -q
make -C test -B
```

The test workflow runs both unit and integration simulations. The separate GDS
workflow performs GF180 hardening, precheck, and gate-level simulation when run
on GitHub. Local RTL simulation does not establish post-layout timing or physical
verification results.
>>>>>>> 2123a08 (Add GTKWave-style demo waveforms)
