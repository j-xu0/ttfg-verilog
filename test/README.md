# Verification

Full per-test record lives in docs/test-evidence.md. Counts below were run as of tapeout.

| Suite | Tests | Passing |
|---|---|---|
| Module sweep (pytest, five files) | 18 nodes | 18 / 18, 107 s wall |
| Chip integration (make) | 19 | 19 / 19, 1426 s wall |
| Host HAL (ctest) | 2 | 2 / 2 |

Install Icarus Verilog and make, then run from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
python -m pytest test/test_spi.py test/test_encoder.py test/test_timebase.py test/test_step_dir.py test/test_shared_controller.py -q
make -C test -B
cmake -S hal -B hal/build && cmake --build hal/build && ctest --test-dir hal/build
```

Run only the sustained blockage test with
`make -C test COCOTB_TEST_FILTER=sustained_motor_blockage_and_release`.
It takes several minutes at the normal clock rate.

For gate-level verification, harden with the matching GF180 flow, place its
powered netlist at `test/gate_level_netlist.v`, point `PDK_ROOT` at a PDK
with `gf180mcuD`, then run `make -C test -B GATES=yes`.
Hierarchy-dependent tests skip under `GATES=yes`. All external pin tests
still run.

## Waveforms

Generate traces with `python3 scripts/gen_waves.py`. Outputs go to ignored
`test/waves/`. View with `gtkwave test/tb.fst test/tb.gtkw` or
`surfer test/tb.fst`. Committed demo captures live in docs/waves.md.

The test workflow also checks full-design synthesis with no variable
divider or modulo cells:

```sh
yosys -p 'read_verilog -I src src/*.v; synth -top tt_um_j_xu0_stepper; check; stat'
```
