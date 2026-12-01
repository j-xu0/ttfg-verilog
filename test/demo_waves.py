# SPDX-License-Identifier: Apache-2.0
"""Short demo scenarios for GTKWave-style PNG renders.

Each test records a small JSON change-list (test/demo_traces/<name>.json)
instead of relying on full FST dumps, so scripts/render_demo_waves.py can
plot exact windows without parsing memory-hungry VCD. Helpers are copied
from test.py so this module stays runnable standalone via:

    make -C test COCOTB_TEST_MODULES=demo_waves COCOTB_TEST_FILTER='demo_waves\.demo_spi$' SIM_BUILD=sim_build/demo-spi
"""

import json
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer, ValueChange
from cocotb.utils import get_sim_time

STATUS_AT_TARGET = 0x2000
STATUS_FAULT = 0x0001 | 0x0002

_pins = 2


async def initialize(dut):
    global _pins
    _pins = 2
    dut.ena.value = 1
    dut.ui_in.value = 2  # CS idle high
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    cocotb.start_soon(Clock(dut.clk, 100, unit="ns").start())
    await Timer(731, unit="ns")
    dut.rst_n.value = 1
    await Timer(1000, unit="ns")


def set_input(dut, bit, value):
    global _pins
    _pins = (_pins & ~(1 << bit)) | (value << bit)
    dut.ui_in.value = _pins


async def spi_begin(dut):
    set_input(dut, 1, 0)
    await Timer(1000, unit="ns")


async def spi_bits(dut, word, count=16):
    response = 0
    for bit in range(count - 1, -1, -1):
        set_input(dut, 2, (word >> bit) & 1)
        await Timer(1000, unit="ns")
        set_input(dut, 0, 1)
        response = (response << 1) | ((int(dut.uo_out.value) >> 6) & 1)
        await Timer(1000, unit="ns")
        set_input(dut, 0, 0)
    await Timer(1000, unit="ns")
    return response


async def spi_frame(dut, word, count=16):
    await spi_begin(dut)
    response = await spi_bits(dut, word, count)
    set_input(dut, 1, 1)
    await Timer(1000, unit="ns")
    return response


def _safe_int(value):
    try:
        return int(value)
    except ValueError:
        return None


class MotorModel:
    """One legal x4 encoder count per STEP rising edge."""

    def __init__(self, dut):
        self.dut = dut
        self.position = 0
        self.phase = 0
        self.steps = 0
        self.rises = []
        self.previous = int(dut.uo_out.value)

    def advance(self, delta):
        self.position += delta
        self.phase = (self.phase + delta) % 4
        phase = (0, 1, 3, 2)[self.phase]
        set_input(self.dut, 3, phase >> 1)
        set_input(self.dut, 4, phase & 1)

    async def run(self):
        while True:
            await ValueChange(self.dut.uo_out)
            await Timer(1, unit="ns")
            pins = _safe_int(self.dut.uo_out.value)
            if pins is None:
                continue
            now = int(get_sim_time(unit="step"))
            if pins & 1 and not self.previous & 1:
                self.steps += 1
                self.rises.append(now)
                direction = 1 if pins & 2 else -1
                await Timer(500, unit="ns")
                self.advance(direction)
            self.previous = pins


async def wait_settled(dut, timeout_us=300000):
    for _ in range(timeout_us // 100):
        word = await spi_frame(dut, 0)
        assert not word & STATUS_FAULT, "unexpected feedback fault"
        if word & STATUS_AT_TARGET:
            assert not int(dut.uo_out.value) & 0x01, "settled with STEP asserted"
            return
        await Timer(100, unit="us")
    raise AssertionError("move did not settle within motor-model timeout")


class Rec:
    """Record (time_ps, value) change-lists for a handful of signals."""

    def __init__(self, dut):
        self.dut = dut
        self._specs = {}

    def add(self, name, handle):
        self._specs[name] = (handle, [])

    async def _watch(self, name):
        handle, pts = self._specs[name]
        v = _safe_int(handle.value)
        if v is not None:
            pts.append([int(get_sim_time(unit="step")), v])
        while True:
            await ValueChange(handle)
            v = _safe_int(handle.value)
            if v is not None:
                pts.append([int(get_sim_time(unit="step")), v])

    def start(self):
        for name in self._specs:
            cocotb.start_soon(self._watch(name))

    def dump(self, name, meta):
        out = Path("demo_traces")
        out.mkdir(exist_ok=True)
        payload = {
            "signals": {n: pts for n, (_, pts) in self._specs.items()},
            "meta": meta,
        }
        (out / f"{name}.json").write_text(json.dumps(payload))


def set_two_inputs(dut, bit1, val1, bit2, val2):
    """Change two input bits in the same timestep (one ui_in assignment)."""
    global _pins
    _pins = (_pins & ~(1 << bit1)) | ((val1 & 1) << bit1)
    _pins = (_pins & ~(1 << bit2)) | ((val2 & 1) << bit2)
    dut.ui_in.value = _pins


@cocotb.test()
async def demo_spi(dut):
    """One PLAN write frame while disabled."""
    await initialize(dut)
    rec = Rec(dut)
    rec.add("ui_in", dut.ui_in)
    rec.add("uo_out", dut.uo_out)
    rec.start()
    await spi_frame(dut, 0xC03F)
    await Timer(5, unit="us")
    rec.dump("demo_spi", {"note": "PLAN write 0xC03F"})


@cocotb.test()
async def demo_trapezoid(dut):
    """400-step triangle: no cruise, STEP gaps fall then rise."""
    await initialize(dut)
    motor = MotorModel(dut)
    cocotb.start_soon(motor.run())
    rec = Rec(dut)
    rec.add("ui_in", dut.ui_in)
    rec.add("uo_out", dut.uo_out)
    rec.add("velcmd", dut.user_project.velocity_command)
    rec.start()
    await spi_frame(dut, 0xC03F)
    await spi_frame(dut, 0x8000 | 400)
    set_input(dut, 5, 1)
    await wait_settled(dut)
    assert motor.position == 400, motor.position
    await spi_frame(dut, 0)
    gaps = [b - a for a, b in zip(motor.rises, motor.rises[1:])]
    print(f"demo_trapezoid: {motor.steps} steps, first gap {gaps[0]/1e6:.1f} us, "
          f"min gap {min(gaps)/1e6:.1f} us, last gap {gaps[-1]/1e6:.1f} us")
    rec.dump("demo_trapezoid", {"rises": motor.rises})


@cocotb.test()
async def demo_cruise(dut):
    """1200-step move: ramps plus a flat 4 kHz cruise top."""
    await initialize(dut)
    motor = MotorModel(dut)
    cocotb.start_soon(motor.run())
    rec = Rec(dut)
    rec.add("ui_in", dut.ui_in)
    rec.add("uo_out", dut.uo_out)
    rec.add("velcmd", dut.user_project.velocity_command)
    rec.start()
    await spi_frame(dut, 0xC03F)
    await spi_frame(dut, 0x8000 | 1200)
    set_input(dut, 5, 1)
    await wait_settled(dut, timeout_us=600000)
    assert motor.position == 1200, motor.position
    await spi_frame(dut, 0)
    gaps = [b - a for a, b in zip(motor.rises, motor.rises[1:])]
    cruise = [g for g in gaps if 240_000_000 <= g <= 260_000_000]
    print(f"demo_cruise: {motor.steps} steps, min gap {min(gaps)/1e6:.1f} us, "
          f"cruise pulses {len(cruise)}")
    rec.dump("demo_cruise", {"rises": motor.rises})


@cocotb.test()
async def demo_enable_drop(dut):
    """Enable falls mid-ramp: STEP dies immediately, INT latches."""
    await initialize(dut)
    motor = MotorModel(dut)
    cocotb.start_soon(motor.run())
    rec = Rec(dut)
    rec.add("ui_in", dut.ui_in)
    rec.add("uo_out", dut.uo_out)
    rec.add("busy", dut.user_project.busy)
    rec.start()
    await spi_frame(dut, 0xC03F)
    await spi_frame(dut, 0x8000 | 400)
    set_input(dut, 5, 1)
    while motor.steps < 6:
        await Timer(100, unit="us")
    t_drop = int(get_sim_time(unit="step"))
    set_input(dut, 5, 0)
    await Timer(3, unit="ms")
    assert int(dut.uo_out.value) & 0x07 == 0, "pins not inhibited after drop"
    assert int(dut.uo_out.value) & 0x08, "abort did not raise INT"
    await spi_frame(dut, 0)
    rec.dump("demo_enable_drop", {"t_drop": t_drop})


@cocotb.test()
async def demo_encoder_fault(dut):
    """Illegal encoder jump mid-move: STEP stops, INT latches."""
    await initialize(dut)
    motor = MotorModel(dut)
    cocotb.start_soon(motor.run())
    rec = Rec(dut)
    rec.add("ui_in", dut.ui_in)
    rec.add("uo_out", dut.uo_out)
    rec.start()
    await spi_frame(dut, 0xC03F)
    await spi_frame(dut, 0x8000 | 400)
    set_input(dut, 5, 1)
    while motor.steps < 4:
        await Timer(100, unit="us")
    await Timer(100, unit="us")
    # Flip both encoder lines at once: a diagonal jump from any phase.
    t_fault = int(get_sim_time(unit="step"))
    set_two_inputs(dut, 3, not ((_pins >> 3) & 1), 4, not ((_pins >> 4) & 1))
    await Timer(100, unit="us")
    assert int(dut.uo_out.value) & 0x08, "fault did not raise INT"
    frozen = motor.steps
    await Timer(3, unit="ms")
    assert motor.steps == frozen, "STEP did not stop after the fault"
    word = await spi_frame(dut, 0)
    assert word & 0x0001, hex(word)
    rec.dump("demo_encoder_fault", {"t_fault": t_fault})
