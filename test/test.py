# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0
"""Top-level tests for tt_um_dinisoliv_systolic_array.

Everything is driven through the pins only, exactly like the RP2040 on the
demo board would, so the same tests also run on the gate-level netlist
(make GATES=yes) where internal signals no longer exist.

Protocol (see docs/info.md):
  uio_in[6:5] = op   00 NOP, 01 WRITE, 10 COMPUTE, 11 READ-SELECT
  uio_in[4:0] = addr
  ui_in       = data (WRITE: one row = two signed int4, element 0 in the low nibble)
  uo_out      = selected result byte
  uio_out[7]  = DONE
"""

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

N = 2
ACC_W = 12
OP_NOP, OP_WRITE, OP_COMPUTE, OP_READ = 0, 1, 2, 3


# ------------------------------------------------------------------ helpers
def wrap(v, bits=ACC_W):
    """Two's-complement wrap, like the hardware accumulator."""
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def matmul(A, B):
    K = len(B)
    return [[sum(A[i][k] * B[k][j] for k in range(K)) for j in range(N)]
            for i in range(N)]


def rand_mat(rows, cols):
    return [[random.randint(-8, 7) for _ in range(cols)] for _ in range(rows)]


def pack_row(values):
    """Two signed int4 values -> one byte, element 0 in the low nibble."""
    return (values[0] & 0xF) | ((values[1] & 0xF) << 4)


# ------------------------------------------------------------------ host driver
async def command(dut, op, addr, data=None, hold=4):
    """Set data/addr first, then op; hold; back to NOP; wait."""
    if data is not None:
        dut.ui_in.value = data
    dut.uio_in.value = addr
    await ClockCycles(dut.clk, 1)
    dut.uio_in.value = (op << 5) | addr
    await ClockCycles(dut.clk, hold)
    dut.uio_in.value = addr
    await ClockCycles(dut.clk, 4)


async def load(dut, A, B):
    """A is N x 2, B is 2 x N (one chunk of K = 2)."""
    for r in range(N):
        await command(dut, OP_WRITE, (0 << 1) | r, pack_row(A[r]))
        await command(dut, OP_WRITE, (1 << 1) | r, pack_row(B[r]))


def done(dut):
    return (int(dut.uio_out.value) >> 7) & 1


async def compute(dut, clear=True, hold=4):
    await command(dut, OP_COMPUTE, int(clear), hold=hold)
    for _ in range(20):
        if done(dut):
            return
        await ClockCycles(dut.clk, 1)
    assert False, "DONE never went high"


async def read_result(dut, i, j):
    idx = i * N + j
    await command(dut, OP_READ, idx * 2)           # lo byte
    lo = int(dut.uo_out.value)
    await command(dut, OP_READ, idx * 2 + 1)       # hi byte
    hi = int(dut.uo_out.value)
    hi = hi - 256 if hi & 0x80 else hi
    return hi * 256 + lo


async def read_all(dut):
    return [[await read_result(dut, i, j) for j in range(N)] for i in range(N)]


async def matmul_chunks(dut, A, B):
    """Full N x K times K x N product, K a multiple of 2, using accumulate mode."""
    K = len(B)
    for c in range(0, K, 2):
        await load(dut, [row[c:c + 2] for row in A], B[c:c + 2])
        await compute(dut, clear=(c == 0))
    return await read_all(dut)


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())   # 50 MHz
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)


# ------------------------------------------------------------------ tests
@cocotb.test()
async def test_smoke(dut):
    """The worked example: [[1,2],[3,4]] x [[5,6],[7,7]] = [[19,20],[43,46]]."""
    await reset(dut)
    assert int(dut.uio_oe.value) == 0x80, "only uio[7] (DONE) may be an output"
    await load(dut, [[1, 2], [3, 4]], [[5, 6], [7, 7]])
    await compute(dut, clear=True)
    C = await read_all(dut)
    dut._log.info(f"C = {C}")
    assert C == [[19, 20], [43, 46]], C


@cocotb.test()
async def test_reset_state(dut):
    """After reset: DONE low and every result reads 0."""
    await reset(dut)
    assert done(dut) == 0
    assert await read_all(dut) == [[0, 0], [0, 0]]


@cocotb.test()
async def test_random_2x2(dut):
    """30 random signed int4 2x2 x 2x2 products, cleared each time."""
    await reset(dut)
    for n in range(30):
        A, B = rand_mat(N, 2), rand_mat(2, N)
        await load(dut, A, B)
        await compute(dut, clear=True)
        C = await read_all(dut)
        assert C == matmul(A, B), f"run {n}: A={A} B={B} got {C}"


@cocotb.test()
async def test_accumulate_example(dut):
    """The K = 4 lesson example, in two chunks: [[30,-4],[34,23]]."""
    await reset(dut)
    A = [[1, 2, 3, 4], [5, 6, 7, -1]]
    B = [[1, 0], [2, 1], [3, 2], [4, -3]]
    assert await matmul_chunks(dut, A, B) == [[30, -4], [34, 23]]


@cocotb.test()
async def test_accumulate_random(dut):
    """Random K = 2, 4, 6, 8 products using accumulate mode."""
    await reset(dut)
    for K in (2, 4, 6, 8, 8, 6, 4, 2):
        A, B = rand_mat(N, K), rand_mat(K, N)
        C = await matmul_chunks(dut, A, B)
        assert C == matmul(A, B), f"K={K}: A={A} B={B} got {C}"


@cocotb.test()
async def test_worst_case(dut):
    """All -8 with K = 16: every result is 64*16 = 1024, still fits in 12 bits.
    One more chunk (K = 18 -> 1152) is also fine; the wrap point is 2047."""
    await reset(dut)
    K = 16
    A = [[-8] * K for _ in range(N)]
    B = [[-8] * N for _ in range(K)]
    assert await matmul_chunks(dut, A, B) == [[1024] * N] * N
    # most negative case: -8 * 7 = -56 per term
    A = [[-8] * K for _ in range(N)]
    B = [[7] * N for _ in range(K)]
    assert await matmul_chunks(dut, A, B) == [[-896] * N] * N


@cocotb.test()
async def test_overflow_wraps(dut):
    """Past 2047 the accumulator wraps like two's complement (documented)."""
    await reset(dut)
    K = 32                                          # 64 * 32 = 2048 -> wraps to -2048
    A = [[-8] * K for _ in range(N)]
    B = [[-8] * N for _ in range(K)]
    assert await matmul_chunks(dut, A, B) == [[wrap(2048)] * N] * N


@cocotb.test()
async def test_long_hold_runs_once(dut):
    """Holding COMPUTE (accumulate) for 50 cycles must add the product only once."""
    await reset(dut)
    A, B = [[1, 2], [3, 4]], [[5, 6], [7, 7]]
    await load(dut, A, B)
    await compute(dut, clear=True)
    await compute(dut, clear=False, hold=50)        # exactly one more product
    assert await read_all(dut) == [[38, 40], [86, 92]]


@cocotb.test()
async def test_results_persist(dut):
    """Reading results and loading new operands don't change the results."""
    await reset(dut)
    A, B = [[1, 2], [3, 4]], [[5, 6], [7, 7]]
    await load(dut, A, B)
    await compute(dut, clear=True)
    assert await read_all(dut) == [[19, 20], [43, 46]]
    await load(dut, rand_mat(N, 2), rand_mat(2, N))  # new data, no compute
    assert await read_all(dut) == [[19, 20], [43, 46]]
