import random
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer

N, IN_W = 2, 4
MASK = (1 << IN_W) - 1


def wrap(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def pack(values):
    """Element 0 -> lowest bits."""
    word = 0
    for idx, v in enumerate(values):
        word |= (v & MASK) << (idx * IN_W)
    return word


def unpack(word):
    return [wrap(word >> (idx * IN_W), IN_W) for idx in range(N)]


def expected_edges(A, B, t):
    """What the array edges must see at cycle t (the skew from step 3's test)."""
    a = [A[i][t - i] if 0 <= t - i < N else 0 for i in range(N)]
    b = [B[t - j][j] if 0 <= t - j < N else 0 for j in range(N)]
    return a, b


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst_n.value = 0
    dut.we.value = dut.sel_b.value = dut.row.value = 0
    dut.wdata.value = dut.t.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1


async def write_row(dut, sel_b, row, values):
    await FallingEdge(dut.clk)
    dut.we.value = 1
    dut.sel_b.value = sel_b
    dut.row.value = row
    dut.wdata.value = pack(values)
    await FallingEdge(dut.clk)
    dut.we.value = 0


async def load(dut, A, B):
    for r in range(N):
        await write_row(dut, 0, r, A[r])   # A row r
        await write_row(dut, 1, r, B[r])   # B row r


async def check_sweep(dut, A, B):
    # Sweep a few cycles past the end to check the edges go back to zero.
    for t in range(3 * N + 1):
        dut.t.value = t
        await Timer(1, unit="ns")          # combinational read: let it settle
        a_exp, b_exp = expected_edges(A, B, t)
        assert unpack(dut.a_left.value.to_unsigned()) == a_exp, \
            f"t={t}: a_left={unpack(dut.a_left.value.to_unsigned())} expected {a_exp}"
        assert unpack(dut.b_top.value.to_unsigned()) == b_exp, \
            f"t={t}: b_top={unpack(dut.b_top.value.to_unsigned())} expected {b_exp}"


@cocotb.test()
async def test_reset_is_zero(dut):
    """Nothing written yet: every edge value must be 0 at every t."""
    await reset(dut)
    zero = [[0] * N for _ in range(N)]
    await check_sweep(dut, zero, zero)


@cocotb.test()
async def test_example(dut):
    await reset(dut)
    A = [[1, 2], [3, 4]]
    B = [[5, 6], [7, 7]]
    await load(dut, A, B)
    await check_sweep(dut, A, B)


@cocotb.test()
async def test_random(dut):
    await reset(dut)
    for _ in range(50):
        A = [[random.randint(-8, 7) for _ in range(N)] for _ in range(N)]
        B = [[random.randint(-8, 7) for _ in range(N)] for _ in range(N)]
        await load(dut, A, B)
        await check_sweep(dut, A, B)


@cocotb.test()
async def test_overwrite_one_row(dut):
    """Writing one row must not disturb the others."""
    await reset(dut)
    A = [[1, 2], [3, 4]]
    B = [[5, 6], [7, 7]]
    await load(dut, A, B)
    await write_row(dut, 0, 1, [-8, 7])    # replace A row 1 only
    A[1] = [-8, 7]
    await check_sweep(dut, A, B)
