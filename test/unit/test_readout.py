"""Unit test for the readout mux.

rsel = {result index, hi}:  rsel 0 = C00 lo, 1 = C00 hi, 2 = C01 lo, 3 = C01 hi,
                            4 = C10 lo, 5 = C10 hi, 6 = C11 lo, 7 = C11 hi.
lo byte = bits [7:0]; hi byte = bits [15:8] of the value sign-extended to 16 bits,
so the host rebuilds it with:  value = int8(hi) * 256 + lo
"""
import random
import cocotb
from cocotb.triggers import Timer

N, ACC_W = 2, 12


def pack_acc(values):
    """values: flat list [C00, C01, C10, C11] of signed ACC_W-bit ints."""
    word = 0
    for idx, v in enumerate(values):
        word |= (v & ((1 << ACC_W) - 1)) << (idx * ACC_W)
    return word


def host_rebuild(lo, hi):
    """What the RP2040 / cocotb test will do with the two bytes."""
    hi_signed = hi - 256 if hi & 0x80 else hi
    return hi_signed * 256 + lo


async def check(dut, values):
    dut.acc_flat.value = pack_acc(values)
    for idx, v in enumerate(values):
        dut.rsel.value = idx * 2          # lo byte
        await Timer(1, unit="ns")
        lo = int(dut.dout.value)
        dut.rsel.value = idx * 2 + 1      # hi byte
        await Timer(1, unit="ns")
        hi = int(dut.dout.value)
        assert lo == v & 0xFF, f"C[{idx}]={v}: lo=0x{lo:02x}"
        assert host_rebuild(lo, hi) == v, f"C[{idx}]={v}: lo=0x{lo:02x} hi=0x{hi:02x}"


@cocotb.test()
async def test_examples(dut):
    """Values from the lessons, plus the 12-bit extremes."""
    await check(dut, [30, -4, 34, 23])
    await check(dut, [1024, -1, 2047, -2048])
    await check(dut, [0, 255, 256, -256])


@cocotb.test()
async def test_random(dut):
    lo, hi = -(1 << (ACC_W - 1)), (1 << (ACC_W - 1)) - 1
    for _ in range(200):
        await check(dut, [random.randint(lo, hi) for _ in range(N * N)])
