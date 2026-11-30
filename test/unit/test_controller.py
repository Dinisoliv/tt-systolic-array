"""Unit tests for the command decoder / FSM.

Host protocol: set addr (and data) first, then op; hold op for a while;
return op to NOP before the next command. Each command must execute
exactly once, however long op is held.
"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

N = 2
OP_NOP, OP_WRITE, OP_COMPUTE, OP_READ = 0, 1, 2, 3
RUN_CYCLES = 3 * N - 2              # t = 0 .. 3N-3


class Recorder:
    """Samples the controller outputs once per cycle (mid-cycle, on the
    falling edge) - i.e. exactly what the datapath sees at the next rising edge."""

    def __init__(self, dut):
        self.dut = dut
        self.log = []
        cocotb.start_soon(self._run())

    async def _run(self):
        while True:
            await FallingEdge(self.dut.clk)
            d = self.dut
            self.log.append(dict(
                we=int(d.we.value), sel_b=int(d.sel_b.value), row=int(d.row.value),
                en=int(d.en.value), clr=int(d.clr.value), t=int(d.t.value),
                done=int(d.done.value)))

    def clear(self):
        self.log = []


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst_n.value = 0
    dut.op.value = OP_NOP
    dut.addr.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)


async def command(dut, op, addr, hold=6, gap=6):
    """Like the RP2040 would: addr first, then op, hold, back to NOP."""
    await FallingEdge(dut.clk)
    dut.addr.value = addr
    await FallingEdge(dut.clk)
    dut.op.value = op
    await ClockCycles(dut.clk, hold)
    await FallingEdge(dut.clk)
    dut.op.value = OP_NOP
    await ClockCycles(dut.clk, gap)


@cocotb.test()
async def test_write_pulses_once(dut):
    """A write held for 20 cycles produces exactly one we pulse."""
    await reset(dut)
    rec = Recorder(dut)
    for sel_b in (0, 1):
        for row in range(N):
            rec.clear()
            await command(dut, OP_WRITE, (sel_b << 1) | row, hold=20)
            pulses = [c for c in rec.log if c["we"]]
            assert len(pulses) == 1, f"expected 1 we pulse, got {len(pulses)}"
            assert pulses[0]["sel_b"] == sel_b and pulses[0]["row"] == row, pulses[0]
            assert not any(c["en"] or c["clr"] for c in rec.log), "write must not compute"


@cocotb.test()
async def test_compute_with_clear(dut):
    """compute(clear): one clr cycle (en low), then en for t = 0..3N-3, then done."""
    await reset(dut)
    rec = Recorder(dut)
    await command(dut, OP_COMPUTE, 0b00001, gap=10)
    active = [c for c in rec.log if c["en"] or c["clr"]]
    assert [c["clr"] for c in active] == [1] + [0] * RUN_CYCLES, active
    assert [c["en"] for c in active] == [0] + [1] * RUN_CYCLES, active
    assert [c["t"] for c in active[1:]] == list(range(RUN_CYCLES)), active
    assert rec.log[-1]["done"] == 1, "done must be high after the run"


@cocotb.test()
async def test_compute_accumulate(dut):
    """compute(keep): no clr at all, same en/t sequence."""
    await reset(dut)
    rec = Recorder(dut)
    await command(dut, OP_COMPUTE, 0b00000, gap=10)
    assert not any(c["clr"] for c in rec.log), "accumulate mode must not clear"
    run = [c for c in rec.log if c["en"]]
    assert [c["t"] for c in run] == list(range(RUN_CYCLES)), run
    assert rec.log[-1]["done"] == 1


@cocotb.test()
async def test_compute_runs_once_when_held(dut):
    """Holding compute for 30 cycles must not restart the run (that would
    double-accumulate)."""
    await reset(dut)
    rec = Recorder(dut)
    await command(dut, OP_COMPUTE, 0b00000, hold=30, gap=10)
    assert sum(c["en"] for c in rec.log) == RUN_CYCLES


@cocotb.test()
async def test_done_drops_on_new_compute(dut):
    await reset(dut)
    rec = Recorder(dut)
    await command(dut, OP_COMPUTE, 1, gap=10)
    assert int(dut.done.value) == 1
    rec.clear()
    await command(dut, OP_COMPUTE, 0, gap=10)
    first_en = next(i for i, c in enumerate(rec.log) if c["en"])
    assert rec.log[first_en]["done"] == 0, "done must be low while running"
    assert rec.log[-1]["done"] == 1


@cocotb.test()
async def test_read_select(dut):
    """read-select latches addr into rsel and does nothing else."""
    await reset(dut)
    rec = Recorder(dut)
    for sel in range(2 * N * N):
        await command(dut, OP_READ, sel)
        assert int(dut.rsel.value) == sel, f"rsel={int(dut.rsel.value)} expected {sel}"
    assert not any(c["we"] or c["en"] or c["clr"] for c in rec.log)
