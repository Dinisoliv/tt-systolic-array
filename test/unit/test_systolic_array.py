import random
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

N, IN_W, ACC_W = 2, 4, 12
MASK = (1 << IN_W) - 1


def wrap(v, bits):
    """Interpret v as a signed `bits`-wide two's-complement number."""
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def pack(values):
    """Pack a list of signed IN_W-bit values: element 0 -> lowest bits."""
    word = 0
    for idx, v in enumerate(values):
        word |= (v & MASK) << (idx * IN_W)
    return word


def read_acc(dut):
    """Return the N x N accumulator matrix as signed Python ints."""
    flat = dut.acc_flat.value.to_unsigned()
    return [[wrap(flat >> ((i * N + j) * ACC_W), ACC_W) for j in range(N)]
            for i in range(N)]


def matmul(A, B):
    K = len(B)
    return [[sum(A[i][k] * B[k][j] for k in range(K)) for j in range(N)]
            for i in range(N)]


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst_n.value = 0
    dut.en.value = dut.clr.value = 0
    dut.a_left.value = dut.b_top.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1


async def clear(dut):
    await FallingEdge(dut.clk)
    dut.clr.value = 1
    await FallingEdge(dut.clk)
    dut.clr.value = 0


async def feed(dut, A, B):
    """Stream an N x K block of A and K x N block of B through the array,
    skewed by hand (step 4 moves this skewing into hardware).
    Row i gets A[i][t-i] at cycle t; column j gets B[t-j][j]."""
    K = len(B)
    cycles = K + 2 * (N - 1)          # last MAC is at t = (N-1) + (N-1) + (K-1)
    dut.en.value = 1
    for t in range(cycles):
        await FallingEdge(dut.clk)
        a = [A[i][t - i] if 0 <= t - i < K else 0 for i in range(N)]
        b = [B[t - j][j] if 0 <= t - j < K else 0 for j in range(N)]
        dut.a_left.value = pack(a)
        dut.b_top.value = pack(b)
    await FallingEdge(dut.clk)        # let the last MAC land
    dut.a_left.value = dut.b_top.value = 0
    dut.en.value = 0


def rand_mat(rows, cols):
    return [[random.randint(-8, 7) for _ in range(cols)] for _ in range(rows)]


@cocotb.test()
async def test_lecture_example(dut):
    """Worked example (8 is out of int4 range -8..7, so B[1][1] is 7 here)."""
    await reset(dut)
    await clear(dut)
    await feed(dut, [[1, 2], [3, 4]], [[5, 6], [7, 7]])
    assert read_acc(dut) == [[19, 20], [43, 46]], read_acc(dut)


@cocotb.test()
async def test_random_square(dut):
    """Random signed int4 N x N times N x N, cleared between runs."""
    await reset(dut)
    for _ in range(50):
        A, B = rand_mat(N, N), rand_mat(N, N)
        await clear(dut)
        await feed(dut, A, B)
        assert read_acc(dut) == matmul(A, B), f"A={A} B={B} got {read_acc(dut)}"


@cocotb.test()
async def test_accumulate_chunks(dut):
    """K = 4 in two chunks of 2 without clearing in between (accumulate mode)."""
    await reset(dut)
    A = [[1, 2, 3, 4], [5, 6, 7, -1]]
    B = [[1, 0], [2, 1], [3, 2], [4, -3]]
    await clear(dut)
    await feed(dut, [r[0:2] for r in A], B[0:2])
    assert read_acc(dut) == [[5, 2], [17, 6]], read_acc(dut)
    await feed(dut, [r[2:4] for r in A], B[2:4])
    assert read_acc(dut) == [[30, -4], [34, 23]], read_acc(dut)


@cocotb.test()
async def test_worst_case(dut):
    """All -8: each C value is 64*K. 12 bits holds 64*16 = 1024 without overflow."""
    await reset(dut)
    await clear(dut)
    K = 16
    A = [[-8] * K for _ in range(N)]
    B = [[-8] * N for _ in range(K)]
    await feed(dut, A, B)
    assert read_acc(dut) == [[1024] * N] * N, read_acc(dut)
