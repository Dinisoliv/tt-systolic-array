import random
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

IN_W, ACC_W = 4, 12

def wrap(v, bits):
    """Interpret v as a signed `bits`-wide two's-complement number."""
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v

@cocotb.test()
async def test_pe_random(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    # reset
    dut.rst_n.value = 0
    dut.en.value = dut.clr.value = 0
    dut.a_in.value = dut.b_in.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1

    acc = a_exp = b_exp = 0  # Python model of the registers
    for cycle in range(500):
        # Drive on the falling edge, so values are stable at the rising edge.
        await FallingEdge(dut.clk)

        # Check what the previous rising edge produced.
        assert dut.a_out.value.to_signed() == a_exp, f"cycle {cycle}: a_out"
        assert dut.b_out.value.to_signed() == b_exp, f"cycle {cycle}: b_out"
        assert dut.acc.value.to_signed() == acc, \
            f"cycle {cycle}: acc={dut.acc.value.to_signed()}, expected {acc}"

        a, b = random.randint(-8, 7), random.randint(-8, 7)
        en = random.random() < 0.8
        clr = random.random() < 0.05
        dut.a_in.value = a & 0xF
        dut.b_in.value = b & 0xF
        dut.en.value = int(en)
        dut.clr.value = int(clr)

        # Update the model to match what the next rising edge should do.
        a_exp, b_exp = a, b
        if clr:
            acc = 0
        elif en:
            acc = wrap(acc + a * b, ACC_W)