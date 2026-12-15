# SPDX-License-Identifier: Apache-2.0
"""Reference implementation of the .CRAW v0.1 codec and container (SPEC.md).

Written for clarity, not speed: it is the tiebreaker for the C++ encoder and
decoder, and the generator of the golden test vectors.
"""
from __future__ import annotations

import json
import math
import struct

import numpy as np

MAGIC = b"CRAW"
TRAILER_MAGIC = b"CRAWEND\0"
VERSION = (0, 2)

# (G1, G2, R, B) positions in the 2x2 cell, index = py * 2 + px.
CFA_LAYOUT = {
    0: (1, 2, 0, 3),  # RGGB
    1: (0, 3, 1, 2),  # GRBG
    2: (0, 3, 2, 1),  # GBRG
    3: (1, 2, 3, 0),  # BGGR
}
CFA_NAMES = {"RGGB": 0, "GRBG": 1, "GBRG": 2, "BGGR": 3, "RGB": 4}
CFA_RGB = 4  # SPEC 3.8: cells (0,0)=R, (0,1)=G, (1,0)=B, (1,1)=0


def rgb_to_cells(rgb: np.ndarray) -> np.ndarray:
    """(H, W, 3) RGB -> (2H, 2W) cell frame for cfa = 4."""
    h, w, _ = rgb.shape
    out = np.zeros((2 * h, 2 * w), np.uint16)
    out[0::2, 0::2], out[0::2, 1::2], out[1::2, 0::2] = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return out


def cells_to_rgb(cells: np.ndarray) -> np.ndarray:
    return np.stack([cells[0::2, 0::2], cells[0::2, 1::2], cells[1::2, 0::2]], -1)

RICE_LIMIT = 24
ESCAPE_BITS = 24


def _crc32c_table():
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0x82F63B78 if c & 1 else c >> 1
        table.append(c)
    return table


_CRC_TABLE = _crc32c_table()


def crc32c(data: bytes) -> int:
    c = 0xFFFFFFFF
    for byte in data:
        c = _CRC_TABLE[(c ^ byte) & 0xFF] ^ (c >> 8)
    return c ^ 0xFFFFFFFF


def default_rice_init(bit_depth: int) -> int:
    return max(1, 1 << max(bit_depth - 8, 0)) * 4


class BitWriter:
    def __init__(self):
        self.out = bytearray()
        self.acc = 0
        self.n = 0

    def put(self, value: int, bits: int):
        self.acc = (self.acc << bits) | (value & ((1 << bits) - 1))
        self.n += bits
        while self.n >= 8:
            self.n -= 8
            self.out.append((self.acc >> self.n) & 0xFF)
        self.acc &= (1 << self.n) - 1

    def finish(self) -> bytes:
        if self.n:
            self.out.append((self.acc << (8 - self.n)) & 0xFF)
            self.n = 0
            self.acc = 0
        return bytes(self.out)


class BitReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0  # bit position

    def get(self, bits: int) -> int:
        v = 0
        for _ in range(bits):
            byte = self.data[self.pos >> 3]
            v = (v << 1) | ((byte >> (7 - (self.pos & 7))) & 1)
            self.pos += 1
        return v

    def zeros_then_one(self, limit: int) -> int:
        q = 0
        while q < limit and self.get(1) == 0:
            q += 1
        if q == limit:
            if self.get(1) != 1:
                raise ValueError("bad escape")
        return q


BLOCK = 16
MAX_BLOCK_K = 16


def _residuals(p, first_pred):
    """Zigzag MED residuals of one tile plane (SPEC 3.4); p is a list of rows."""
    h, w = len(p), len(p[0])
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if x == 0 and y == 0:
                pred = first_pred
            elif y == 0:
                pred = p[y][x - 1]
            elif x == 0:
                pred = p[y - 1][x]
            else:
                pred = _med(p[y][x - 1], p[y - 1][x], p[y - 1][x - 1])
            e = p[y][x] - pred
            out[y][x] = 2 * e if e >= 0 else -2 * e - 1
    return out


def _med(a, b, c):
    if c >= max(a, b):
        return min(a, b)
    if c <= min(a, b):
        return max(a, b)
    return a + b - c


def _block_k(y, bx, sums, lens, rice_init):
    """k for block bx of row y from causal block sums (SPEC 3.4)."""
    n = lens[bx]
    up = (sums[y - 1][bx] * BLOCK) // n if y > 0 else None
    left = sums[y][bx - 1] if bx > 0 else None
    if up is None and left is None:
        s = rice_init * 2 * BLOCK
    elif up is None:
        s = 2 * left
    elif left is None:
        s = 2 * up
    else:
        s = up + left
    v = (s * 11) >> 4
    return min(((v >> 5) + 1).bit_length() - 1, MAX_BLOCK_K)


def _block_lens(w):
    return [min(BLOCK, w - x) for x in range(0, w, BLOCK)]


def _put_code(bw, u, k):
    q = u >> k
    if q < RICE_LIMIT:
        bw.put(1, q + 1)
        bw.put(u, k)
    else:
        bw.put(1, RICE_LIMIT + 1)
        bw.put(u, ESCAPE_BITS)


def _encode_plane(bw, p, first_pred, rice_init):
    u = _residuals(p, first_pred)
    lens = _block_lens(len(p[0]))
    sums = []
    for y, row in enumerate(u):
        sums.append([sum(row[i * BLOCK:i * BLOCK + n]) for i, n in enumerate(lens)])
        for bx, n in enumerate(lens):
            k = _block_k(y, bx, sums, lens, rice_init)
            for x in range(bx * BLOCK, bx * BLOCK + n):
                _put_code(bw, row[x], k)


def _decode_plane(br, w, h, first_pred, rice_init):
    lens = _block_lens(w)
    p = [[0] * w for _ in range(h)]
    sums = []
    for y in range(h):
        sums.append([0] * len(lens))
        for bx, n in enumerate(lens):
            k = _block_k(y, bx, sums, lens, rice_init)
            for x in range(bx * BLOCK, bx * BLOCK + n):
                q = br.zeros_then_one(RICE_LIMIT)
                u = (q << k) | br.get(k) if q < RICE_LIMIT else br.get(ESCAPE_BITS)
                sums[y][bx] += u
                e = u >> 1 if u & 1 == 0 else -((u + 1) >> 1)
                if x == 0 and y == 0:
                    pred = first_pred
                elif y == 0:
                    pred = p[y][x - 1]
                elif x == 0:
                    pred = p[y - 1][x]
                else:
                    pred = _med(p[y][x - 1], p[y - 1][x], p[y - 1][x - 1])
                p[y][x] = pred + e
    return p


# ---------------------------------------------------------- codec 2: CRAW-Live

def _live_residuals(p, first_pred):
    """CRAW-Live prediction (SPEC 3.6): left neighbour in the plane; the first
    sample of a row uses the sample above (first_pred for the very first)."""
    out = []
    for y, row in enumerate(p):
        prev = first_pred if y == 0 else p[y - 1][0]
        r = []
        for v in row:
            e = v - prev
            r.append(2 * e if e >= 0 else -2 * e - 1)
            prev = v
        out.append(r)
    return out


def _live_encode_row(widths, data, p, y, first_pred):
    """Fixed-width packing per 16-sample block of plane row y (SPEC 3.6)."""
    prev = first_pred if y == 0 else p[y - 1][0]
    row = []
    for v in p[y]:
        e = v - prev
        row.append(2 * e if e >= 0 else -2 * e - 1)
        prev = v
    if True:
        for x0 in range(0, len(row), BLOCK):
            blk = row[x0:x0 + BLOCK]
            w = max(blk).bit_length()
            if w < 15:
                widths.append(w)
            else:
                widths.extend([15, w - 15])
            acc, n = 0, 0
            for v in blk:
                acc |= v << n
                n += w
            data.extend(acc.to_bytes((n + 7) // 8, "little") if n else b"")


def _live_decode_row(nibbles, data, pos, p, y, w_, first_pred):
    if True:
        prev = first_pred if y == 0 else p[y - 1][0]
        for x0 in range(0, w_, BLOCK):
            n = min(BLOCK, w_ - x0)
            w = next(nibbles)
            if w == 15:
                w = 15 + next(nibbles)
            nbytes = (n * w + 7) // 8
            acc = int.from_bytes(data[pos:pos + nbytes], "little")
            pos += nbytes
            for i in range(n):
                u = (acc >> (i * w)) & ((1 << w) - 1)
                prev = prev + (u >> 1 if u & 1 == 0 else -((u + 1) >> 1))
                p[y][x0 + i] = prev
    return pos


# ------------------------------------------------- codec 3: CRAW-Live v2 (PFOR)

PFOR_MAX_EXC = 15


def _avg4_pred(p, x, y, first_pred):
    """SPEC 3.7 prediction inside one tile plane."""
    w = len(p[0])
    if y == 0:
        return first_pred if x == 0 else p[0][x - 1]
    if x == 0:
        return p[y - 1][0]
    L, U, UL = p[y][x - 1], p[y - 1][x], p[y - 1][x - 1]
    UR = p[y - 1][x + 1] if x + 1 < w else U
    return (L + U + UL + UR + 2) >> 2


def _width_nibbles(out, v):
    if v < 15:
        out.append(v)
    else:
        out.extend([15, v - 15])


def _read_width(nibbles):
    v = next(nibbles)
    return v + next(nibbles) if v == 15 else v


def _pack_bits(data, values, w):
    acc, n = 0, 0
    for v in values:
        acc |= v << n
        n += w
    data.extend(acc.to_bytes((n + 7) // 8, "little") if n else b"")


PFOR_TAG = 14   # first nibble: 0..13 plain width, 14 PFOR block, 15 escape (14 + next)


def _pfor_choose(blk, pfor=True):
    """(k, exceptions, bw) minimising the block's bits (SPEC 3.7)."""
    bw = max(blk).bit_length()
    plain = len(blk) * bw + (4 if bw < 14 else 8)
    best = (plain, bw, [])
    for k in (range(max(0, bw - 8), bw) if pfor else ()):
        exc = [i for i, v in enumerate(blk) if v >> k]
        if not exc or len(exc) > PFOR_MAX_EXC:
            continue
        hb = bw - k
        # tag + k + count + high width + one index nibble per exception
        cost = len(blk) * k + 4 + (4 if k < 15 else 8) + 4 + (4 if hb < 15 else 8) + len(exc) * (4 + hb)
        if cost < best[0]:
            best = (cost, k, exc)
    return best[1], best[2], bw


def _pfor_encode_row(nib, data, u, pfor=False):
    for x0 in range(0, len(u), BLOCK):
        blk = u[x0:x0 + BLOCK]
        k, exc, bw = _pfor_choose(blk, pfor)
        if not exc:
            if bw < PFOR_TAG:
                nib.append(bw)
            else:
                nib.extend([15, bw - PFOR_TAG])  # escape: width 14..29
            _pack_bits(data, blk, bw)
            continue
        nib.append(PFOR_TAG)
        _width_nibbles(nib, k)
        nib.append(len(exc))
        hb = bw - k
        _width_nibbles(nib, hb)
        nib.extend(exc)
        mask = (1 << k) - 1
        _pack_bits(data, [v & mask for v in blk], k)
        _pack_bits(data, [blk[i] >> k for i in exc], hb)


def _unpack_bits(data, pos, count, w):
    nbytes = (count * w + 7) // 8
    acc = int.from_bytes(data[pos:pos + nbytes], "little")
    return [(acc >> (i * w)) & ((1 << w) - 1) for i in range(count)], pos + nbytes


def _pfor_decode_row(nibbles, data, pos, width):
    u = []
    for x0 in range(0, width, BLOCK):
        n = min(BLOCK, width - x0)
        t = next(nibbles)
        if t != PFOR_TAG:
            w = t if t < 15 else PFOR_TAG + next(nibbles)
            vals, pos = _unpack_bits(data, pos, n, w)
            u.extend(vals)
            continue
        k = _read_width(nibbles)
        ne = next(nibbles)
        hb = _read_width(nibbles)
        idx = [next(nibbles) for _ in range(ne)]
        low, pos = _unpack_bits(data, pos, n, k)
        high, pos = _unpack_bits(data, pos, ne, hb)
        for i, h in zip(idx, high):
            low[i] |= h << k
        u.extend(low)
    return u, pos


def _unzigzag(u):
    return u >> 1 if u & 1 == 0 else -((u + 1) >> 1)


def _pack_nibbles(ns):
    out = bytearray((len(ns) + 1) // 2)
    for i, v in enumerate(ns):
        out[i // 2] |= v << (4 * (i & 1))
    return bytes(out)


def _iter_nibbles(b):
    for byte in b:
        yield byte & 15
        yield byte >> 4


def split_planes(raw):
    return [raw[py::2, px::2] for py in (0, 1) for px in (0, 1)]


# ------------------------------------------------- codec 4: Desktop Compact

def _compact_pred(p, x, y, first, mode):
    if not y:
        return p[y][x - 1] if x else first
    if not x:
        return p[y - 1][0]
    L, U, UL = p[y][x - 1], p[y - 1][x], p[y - 1][x - 1]
    UR = p[y - 1][min(x + 1, len(p[0]) - 1)]
    if mode == 1:
        return _med(L, U, UL)
    if mode == 2:
        return (L + U + 1) >> 1
    if mode == 3:
        return (2 * L + U + UR + 2) >> 2
    return (L + U + UL + UR + 2) >> 2


def _compact_encode(subs, first):
    best = None
    for mode in range(4):
        blocks, ks, cost = [], [], 0
        for p in subs:
            for y, row in enumerate(p):
                u = []
                for x, v in enumerate(row):
                    e = v - _compact_pred(p, x, y, first, mode)
                    u.append(2 * e if e >= 0 else -2 * e - 1)
                for x in range(0, len(row), 16):
                    b = u[x:x + 16]
                    costs = [sum((v >> k) + 1 + k if (v >> k) < 24 else 49 for v in b) for k in range(16)]
                    k = min(range(16), key=lambda k: costs[k])
                    blocks.append(b)
                    ks.append(k)
                    cost += costs[k]
        if best is None or cost < best[0]:
            best = cost, mode, blocks, ks
    _, mode, blocks, ks = best
    bw = BitWriter()
    for b, k in zip(blocks, ks):
        for u in b:
            q = u >> k
            if q < 24:
                bw.put(1, q + 1)
                bw.put(u, k)
            else:
                bw.put(1, 25)
                bw.put(u, 24)
    return bytes([mode]) + _pack_nibbles(ks) + bw.finish()


def _compact_decode(data, tw, th, first):
    mode = data[1]
    if mode > 3:
        raise ValueError("bad compact predictor")
    nb = (4 * th * ((tw + 15) // 16) + 1) // 2
    ks = _iter_nibbles(data[2:2 + nb])
    br = BitReader(data[2 + nb:])
    cells = [[[0] * tw for _ in range(th)] for _ in range(4)]
    for p in cells:
        for y in range(th):
            for x0 in range(0, tw, 16):
                k = next(ks)
                for x in range(x0, min(x0 + 16, tw)):
                    q = br.zeros_then_one(24)
                    u = br.get(24) if q == 24 else (q << k) | br.get(k)
                    v = _compact_pred(p, x, y, first, mode) + _unzigzag(u)
                    if not 0 <= v <= 65535:
                        raise ValueError("compact sample out of range")
                    p[y][x] = v
    return cells


# ---- codec 5: CRAW Dense (SPEC 3.10) ----------------------------------------

DENSE_LAYOUT = {**CFA_LAYOUT, CFA_RGB: (1, 3, 0, 2)}  # RGB cells: G, unused, R, B
DENSE_LIMIT = 24


def _wrap16(v):
    """v modulo 2^16 as a signed 16-bit value."""
    return ((v + 32768) & 65535) - 32768


def _clamped(p, x, y):
    """Sample at (x, y) with coordinates clamped to the tile."""
    return p[min(max(y, 0), len(p) - 1)][min(max(x, 0), len(p[0]) - 1)]


def _dense_green(planes, layout, i, x, y):
    """Half the sum of the four greens touching sample (x, y) of plane i (R or B)."""
    if layout == DENSE_LAYOUT[CFA_RGB]:
        total = 4 * planes[0][y][x]
    else:
        row, col = divmod(layout[i], 2)
        total = 0
        for g in (0, 1):
            g_row, g_col = divmod(layout[g], 2)
            total += planes[g][y][x]
            if g_row == row:
                total += _clamped(planes[g], x + (-1 if g_col > col else 1), y)
            else:
                total += _clamped(planes[g], x, y + (1 if g_row < row else -1))
    return (total + 1) >> 1


def _dense_taps(planes, layout, i, x, y):
    """Tap values of sample (x, y), x > 0 and y > 0; uses decoded samples only."""
    p = planes[i]
    up = p[y - 1][x]
    taps = [p[y][x - 1] - up, p[y - 1][x - 1] - up, _clamped(p, x + 1, y - 1) - up,
            _clamped(p, x, y - 2) - up, _clamped(p, x - 2, y) - up]
    if i == 1:
        left = -(layout[0] & 1)
        taps += [_clamped(planes[0], x + left + dx, y + dy) - up for dy in (0, 1) for dx in (0, 1)]
    elif i >= 2:
        g = _dense_green(planes, layout, i, x, y)
        taps += [g - _dense_green(planes, layout, i, x, y - 1), g - _dense_green(planes, layout, i, x - 1, y)]
    return [_wrap16(t) for t in taps]


def _dense_fit(planes, layout, i):
    """Canonical encoder weights: regularised least squares in binary64."""
    p = planes[i]
    h, w = len(p), len(p[0])
    n = (5, 9, 7, 7)[i]
    weights = [16, 16, 16] + [0] * (n - 3)
    width = (w - 1) & ~7
    if width == 0 or h < 2:
        return weights
    m = [[0] * n for _ in range(n)]
    t = [0] * n
    for y in range(min(8, h - 1), h, 16):
        for x in range(1, width + 1):
            f = _dense_taps(planes, layout, i, x, y)
            e = _wrap16(p[y][x] - p[y - 1][x])
            for j in range(n):
                t[j] += f[j] * e
                for k in range(n):
                    m[j][k] += f[j] * f[k]
    a = [[float(v) for v in row] for row in m]
    b = [float(v) for v in t]
    for j in range(n):
        a[j][j] += 16.0
    for j in range(n):
        if not a[j][j] >= 1.0:
            return weights
        for r in range(j + 1, n):
            f = a[r][j] / a[j][j]
            for k in range(j, n):
                a[r][k] -= f * a[j][k]
            b[r] -= f * b[j]
    s = [0.0] * n
    for j in reversed(range(n)):
        v = b[j]
        for k in range(j + 1, n):
            v -= a[j][k] * s[k]
        s[j] = v / a[j][j]
    return [int(min(max(math.floor(v * 64.0 + 0.5), -128), 127)) for v in s]


def _dense_pred(planes, layout, i, x, y, weights, bit_depth):
    p = planes[i]
    if y == 0:
        return p[0][x - 1] if x else 1 << (bit_depth - 1)
    if x == 0:
        return p[y - 1][0]
    total = sum(w * t for w, t in zip(weights, _dense_taps(planes, layout, i, x, y)))
    return p[y - 1][x] + ((total + 32) >> 6)


def _dense_activity(row):
    m = [min((u + 1) >> 1, 2047) for u in row]
    return [2 * m[x] + m[max(x - 1, 0)] + m[min(x + 1, len(m) - 1)] for x in range(len(m))]


def _dense_k(act, i, x, y, h, rgb, rice_init):
    """Rice parameter from finished activity rows; act[plane][row][x]."""
    own = act[i][y - 1][x] if y else None
    if i == 0:
        if y == 0:
            s = rice_init
        else:
            s = own + (act[0][y - 2][x] if y > 1 else own)
    else:
        if i == 1:
            b, c = act[0][y][x], act[0][min(y + 1, h - 1)][x]
        else:
            c = act[0 if rgb else 1][y][x]
            b = act[2][y][x] if i == 3 else c
        other = (b + c + 1) >> 1
        s = (own if y else other) + other
    return min(max(((3 * s + 12) >> 4).bit_length() - 1, 0), 11)


class _LsbWriter:
    def __init__(self):
        self.value, self.bits = [], 0

    def put(self, v, n):
        self.value += [(v >> j) & 1 for j in range(n)]

    def finish(self):
        bits = self.value + [0] * (-len(self.value) % 8)
        return bytes(sum(bits[j + b] << b for b in range(8)) for j in range(0, len(bits), 8))


class _LsbReader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def get(self, n):
        v = 0
        for j in range(n):
            if self.pos >= 8 * len(self.data):
                raise ValueError("truncated dense stream")
            v |= ((self.data[self.pos >> 3] >> (self.pos & 7)) & 1) << j
            self.pos += 1
        return v

    def code(self, k):
        q = 0
        while q < DENSE_LIMIT and self.get(1) == 0:
            q += 1
        if q == DENSE_LIMIT:
            self.get(1)
            return self.get(16)
        return (q << k) | self.get(k)


def _dense_encode(planes, layout, bit_depth, rice_init):
    """`planes` in coding order G1, G2, R, B (lists of rows)."""
    rgb = layout == DENSE_LAYOUT[CFA_RGB]
    h, w = len(planes[0]), len(planes[0][0])
    half = 1 << (bit_depth - 1)
    header = b""
    streams = [_LsbWriter() for _ in range(4)]
    act = [[None] * h for _ in range(4)]
    for i in range(4):
        if rgb and i == 1:
            continue
        weights = _dense_fit(planes, layout, i)
        header += struct.pack(f"<{len(weights)}b", *weights)
        for y in range(h):
            row = []
            for x in range(w):
                e = planes[i][y][x] - _dense_pred(planes, layout, i, x, y, weights, bit_depth)
                e = ((e + half) & (2 * half - 1)) - half
                row.append(2 * e if e >= 0 else -2 * e - 1)
            act[i][y] = _dense_activity(row)
            for x, u in enumerate(row):
                k = _dense_k(act, i, x, y, h, rgb, rice_init)
                out = streams[(x // 16) % 4]
                q = u >> k
                if q < DENSE_LIMIT:
                    out.put(1 << q, q + 1)
                    out.put(u, k)
                else:
                    out.put(1 << DENSE_LIMIT, DENSE_LIMIT + 1)
                    out.put(u, 16)
    data = [s.finish() for s in streams]
    return header + struct.pack("<3I", *(len(d) for d in data[:3])) + b"".join(data)


def _dense_decode(data, layout, bit_depth, rice_init, tw, th):
    """Coded tile after its mode byte -> planes in coding order."""
    rgb = layout == DENSE_LAYOUT[CFA_RGB]
    weights, pos = [None] * 4, 0
    for i, n in enumerate((5, 9, 7, 7)):
        if not (rgb and i == 1):
            weights[i] = struct.unpack_from(f"<{n}b", data, pos)
            pos += n
    sizes = struct.unpack_from("<3I", data, pos)
    pos += 12
    streams = []
    for n in sizes:
        streams.append(_LsbReader(data[pos:pos + n]))
        pos += n
    streams.append(_LsbReader(data[pos:]))
    planes = [[[0] * tw for _ in range(th)] for _ in range(4)]
    act = [[None] * th for _ in range(4)]
    for i in range(4):
        if rgb and i == 1:
            continue
        for y in range(th):
            row = [streams[(x // 16) % 4].code(_dense_k(act, i, x, y, th, rgb, rice_init)) for x in range(tw)]
            act[i][y] = _dense_activity(row)
            for x, u in enumerate(row):
                v = _dense_pred(planes, layout, i, x, y, weights[i], bit_depth) + _unzigzag(u)
                planes[i][y][x] = v & ((1 << bit_depth) - 1)
    return planes


# ------------------------------------------------- codec 6: CRAW Live VL

MAX_KNOTS = 63
MAX_STEP = 4095


def noise_steps(gain, read_var, black, bit_depth, quality=1.0):
    """Step table for the measured noise variance read_var + gain * (x - black)."""
    out, last = [], 1
    for x in range(1 << bit_depth):
        sigma = (read_var + gain * max(0.0, x - black)) ** 0.5
        s = int(min(max(quality * sigma + 0.5, 1.0), MAX_STEP))
        if s >= last + max(1, last // 16) and len(out) < MAX_KNOTS:
            out.append((x, s))
            last = s
    return out


class _Steps:
    def __init__(self, knots, white, bit_depth):
        if len(knots) > MAX_KNOTS or not 0 <= white < 1 << bit_depth:
            raise ValueError("bad step table")
        for i, (level, step) in enumerate(knots):
            if not 1 <= step <= MAX_STEP or level >= 1 << bit_depth or (i and level <= knots[i - 1][0]):
                raise ValueError("bad step table")
        self.knots, self.step = knots, [1] + [s for _, s in knots]
        self.white = white or (1 << bit_depth) - 1

    def index(self, level):
        return sum(1 for k, _ in self.knots if k <= level)


def _vl_k(up, left, rice_init, step):
    if up is None and left is None:
        s = rice_init * 2 * BLOCK
    elif up is None or left is None:
        s = 2 * (left if up is None else up)
    else:
        s = up + left
    v = ((s // step) * 11) >> 4
    return min(((v >> 5) + 1).bit_length() - 1, MAX_BLOCK_K)


def _vl_encode_plane(p, first, rice_init, st):
    """Returns (bit stream, decoded rows)."""
    bw, h, w = BitWriter(), len(p), len(p[0])
    rec, prev = [[0] * w for _ in range(h)], None
    for y in range(h):
        cur = []
        for bx, n in enumerate(_block_lens(w)):
            xs = range(bx * BLOCK, bx * BLOCK + n)
            causal = used = 0
            if y:
                causal = used = st.index(sum(rec[y - 1][x] for x in xs) // n)
                S = st.step[causal]
                if S > 1:
                    own = st.index(min(p[y][x] for x in xs))
                    if max(p[y][x] for x in xs) + S // 2 >= st.white:
                        used = 0
                    elif 2 * S > 3 * st.step[own] + 1:
                        used = own
            S = st.step[used]
            u = []
            for x in xs:
                half = S // 2
                if S % 2 == 0 and ((p[y][x - 1] if x else 0) ^ p[y - 1][x]) & 1:
                    half -= 1
                q = (p[y][x] + half) // S
                rec[y][x] = q * S
                e = q - (_avg4_pred(rec, x, y, first) + S // 2) // S
                u.append(2 * e if e >= 0 else -2 * e - 1)
            k = _vl_k(prev[bx] if y else None, cur[bx - 1] if bx else None, rice_init, S)
            if st.step[causal] != 1:
                bw.put(0, 1) if used == causal else bw.put(64 | used, 7)
            for v in u:
                _put_code(bw, v, k)
            cur.append(sum(u) * S * BLOCK // n)
        prev = cur
    return bw.finish(), rec


def _vl_decode_plane(data, w, h, first, rice_init, st):
    br, p, prev = BitReader(data), [[0] * w for _ in range(h)], None
    for y in range(h):
        cur = []
        for bx, n in enumerate(_block_lens(w)):
            xs = range(bx * BLOCK, bx * BLOCK + n)
            used = st.index(sum(p[y - 1][x] for x in xs) // n) if y else 0
            if st.step[used] != 1 and br.get(1):
                used = br.get(6)
            S = st.step[used]
            k = _vl_k(prev[bx] if y else None, cur[bx - 1] if bx else None, rice_init, S)
            total = 0
            for x in xs:
                q = br.zeros_then_one(RICE_LIMIT)
                u = (q << k) | br.get(k) if q < RICE_LIMIT else br.get(ESCAPE_BITS)
                total += u
                p[y][x] = ((_avg4_pred(p, x, y, first) + S // 2) // S + _unzigzag(u)) * S
            cur.append(total * S * BLOCK // n)
        prev = cur
    return p


def encode_frame(raw: np.ndarray, bit_depth: int, cfa: int, tile: int = 128,
                 rice_init: int | None = None, codec: int = 1, frame_crc: bool = True,
                 pfor: bool = False, steps=(), white: int = 0) -> bytes:
    """Encodes a (H, W) uint16 Bayer frame into a codec payload (SPEC 3.1).

    Codec 6 only: `steps` is a list of (level, step), see noise_steps()."""
    raw = np.ascontiguousarray(raw, dtype=np.uint16)
    h, w = raw.shape
    if w % 2 or h % 2:
        raise ValueError("width and height must be even")
    if cfa == CFA_RGB and codec not in (2, 3, 4, 5, 6):
        raise ValueError("RGB frames (cfa 4) need codec 2 to 6")
    if cfa == CFA_RGB and raw[1::2, 1::2].any():
        raise ValueError("RGB frames: the unused cell must be zero")
    if int(raw.max(initial=0)) >= 1 << bit_depth:
        raise ValueError("sample exceeds bit depth")
    if rice_init is None:
        rice_init = default_rice_init(bit_depth)
    planes = split_planes(raw)
    # Codec 1 reorders planes by colour; the others code cells by position.
    g1i, g2i, ri, bi = CFA_LAYOUT[cfa] if cfa in CFA_LAYOUT else (0, 1, 2, 3)
    ordered = [planes[g1i], planes[g2i], planes[ri], planes[bi]]
    g1 = ordered[0].astype(np.int64)
    coded = [g1] + [o.astype(np.int64) - g1 for o in ordered[1:]]
    pw, ph = w // 2, h // 2
    tiles = []
    st = _Steps(list(steps), white, bit_depth) if codec == 6 else None
    decoded = raw.copy()  # what the decoder outputs; differs from raw only for codec 6
    for ty in range(0, ph, tile):
        for tx in range(0, pw, tile):
            if codec == 6:
                first = 1 << (bit_depth - 1)
                parts = [_vl_encode_plane(pl[ty:ty + tile, tx:tx + tile].astype(np.int64).tolist(),
                                          first, rice_init, st) for pl in planes]
                body = struct.pack("<3I", *(len(s) for s, _ in parts[:3])) + b"".join(s for s, _ in parts)
            elif codec == 5:
                layout = DENSE_LAYOUT[cfa]
                subs = [planes[c][ty:ty + tile, tx:tx + tile].astype(np.int64).tolist() for c in layout]
                body = _dense_encode(subs, layout, bit_depth, rice_init)
            elif codec == 4:
                subs = [pl[ty:ty + tile, tx:tx + tile].astype(np.int64).tolist() for pl in planes]
                body = _compact_encode(subs, 1 << (bit_depth - 1))
            elif codec == 3:
                nib, data = [], bytearray()
                subs = [pl[ty:ty + tile, tx:tx + tile].astype(np.int64).tolist() for pl in planes]
                first = 1 << (bit_depth - 1)
                for y in range(len(subs[0])):
                    for cell in range(4):
                        p = subs[cell]
                        u = []
                        for x in range(len(p[0])):
                            e = p[y][x] - _avg4_pred(p, x, y, first)
                            u.append(2 * e if e >= 0 else -2 * e - 1)
                        _pfor_encode_row(nib, data, u, pfor)
                packed = _pack_nibbles(nib)
                body = struct.pack("<I", len(packed)) + packed + bytes(data)
            elif codec == 2:
                # Rows of the tile, then cells (py, px) in order; no colour transform.
                widths, data = [], bytearray()
                subs = [pl[ty:ty + tile, tx:tx + tile].astype(np.int64).tolist() for pl in planes]
                for y in range(len(subs[0])):
                    for cell in range(4):
                        _live_encode_row(widths, data, subs[cell], y, 1 << (bit_depth - 1))
                nib = _pack_nibbles(widths)
                body = struct.pack("<I", len(nib)) + nib + bytes(data)
            else:
                bw = BitWriter()
                for i, plane in enumerate(coded):
                    sub = plane[ty:ty + tile, tx:tx + tile].tolist()
                    first = 1 << (bit_depth - 1) if i == 0 else 0
                    _encode_plane(bw, sub, first, rice_init)
                body = bw.finish()
            stored = b"".join(o[ty:ty + tile, tx:tx + tile].astype("<u2").tobytes()
                              for o in (planes if codec != 1 else ordered))
            tiles.append(b"\0" + body if len(body) < len(stored) else b"\1" + stored)
            if codec == 6 and len(body) < len(stored):
                for cell, (_, rec) in enumerate(parts):
                    decoded[cell >> 1::2, cell & 1::2][ty:ty + tile, tx:tx + tile] = rec
    offsets = [0]
    for t in tiles:
        offsets.append(offsets[-1] + len(t))
    head = struct.pack("<BBBBIIHHII", codec, bit_depth, cfa, 0 if frame_crc else 1, w, h, tile, rice_init,
                       crc32c(decoded.astype("<u2").tobytes()) if frame_crc else 0, len(tiles))
    if codec == 6:
        head += struct.pack("<HH", len(steps), white) + b"".join(struct.pack("<HH", *s) for s in steps)
    return head + struct.pack(f"<{len(offsets)}I", *offsets) + b"".join(tiles)


def decode_frame(payload: bytes) -> tuple[np.ndarray, dict]:
    codec, bit_depth, cfa, flags, w, h, tile, rice_init, crc, count = \
        struct.unpack_from("<BBBBIIHHII", payload, 0)
    if codec not in (1, 2, 3, 4, 5, 6):
        raise ValueError(f"unknown codec {codec}")
    pos = 24
    if codec == 6:
        n, white = struct.unpack_from("<HH", payload, pos)
        st = _Steps([struct.unpack_from("<HH", payload, pos + 4 + 4 * i) for i in range(n)], white, bit_depth)
        pos += 4 + 4 * n
    offsets = struct.unpack_from(f"<{count + 1}I", payload, pos)
    base = pos + 4 * (count + 1)
    pw, ph = w // 2, h // 2
    ordered = [np.zeros((ph, pw), np.int64) for _ in range(4)]
    live = [[np.zeros((ph, pw), np.int64) for _ in range(2)] for _ in range(2)]
    t = 0
    for ty in range(0, ph, tile):
        for tx in range(0, pw, tile):
            th, tw = min(tile, ph - ty), min(tile, pw - tx)
            data = payload[base + offsets[t]: base + offsets[t + 1]]
            if data[0] == 1:
                vals = np.frombuffer(data[1:], "<u2").astype(np.int64).reshape(4, th, tw)
                for i in range(4):
                    if codec != 1:
                        live[i >> 1][i & 1][ty:ty + th, tx:tx + tw] = vals[i]
                    else:
                        ordered[i][ty:ty + th, tx:tx + tw] = vals[i]
            elif codec == 6:
                first, sizes, at = 1 << (bit_depth - 1), struct.unpack_from("<3I", data, 1), 13
                for cell in range(4):
                    end = at + sizes[cell] if cell < 3 else len(data)
                    live[cell >> 1][cell & 1][ty:ty + th, tx:tx + tw] = np.array(
                        _vl_decode_plane(data[at:end], tw, th, first, rice_init, st))
                    at = end
            elif codec == 5:
                layout = DENSE_LAYOUT[cfa]
                planes = _dense_decode(data[1:], layout, bit_depth, rice_init, tw, th)
                for cell, p in zip(layout, planes):
                    live[cell >> 1][cell & 1][ty:ty + th, tx:tx + tw] = np.array(p)
            elif codec == 4:
                cells = _compact_decode(data, tw, th, 1 << (bit_depth - 1))
                for cell in range(4):
                    live[cell >> 1][cell & 1][ty:ty + th, tx:tx + tw] = np.array(cells[cell])
            elif codec == 3:
                (nlen,) = struct.unpack_from("<I", data, 1)
                nibbles = _iter_nibbles(data[5:5 + nlen])
                body, pos = data[5 + nlen:], 0
                cells = [[[0] * tw for _ in range(th)] for _ in range(4)]
                first = 1 << (bit_depth - 1)
                for y in range(th):
                    for cell in range(4):
                        u, pos = _pfor_decode_row(nibbles, body, pos, tw)
                        p = cells[cell]
                        for x in range(tw):
                            p[y][x] = _avg4_pred(p, x, y, first) + _unzigzag(u[x])
                for cell in range(4):
                    live[cell >> 1][cell & 1][ty:ty + th, tx:tx + tw] = np.array(cells[cell])
            elif codec == 2:
                (nlen,) = struct.unpack_from("<I", data, 1)
                nibbles = _iter_nibbles(data[5:5 + nlen])
                body, pos = data[5 + nlen:], 0
                cells = [[[0] * tw for _ in range(th)] for _ in range(4)]
                for y in range(th):
                    for cell in range(4):
                        pos = _live_decode_row(nibbles, body, pos, cells[cell], y, tw, 1 << (bit_depth - 1))
                for cell in range(4):
                    live[cell >> 1][cell & 1][ty:ty + th, tx:tx + tw] = np.array(cells[cell])
            else:
                br = BitReader(data[1:])
                planes = []
                for i in range(4):
                    first = 1 << (bit_depth - 1) if i == 0 else 0
                    planes.append(np.array(_decode_plane(br, tw, th, first, rice_init)))
                ordered[0][ty:ty + th, tx:tx + tw] = planes[0]
                for i in range(1, 4):
                    ordered[i][ty:ty + th, tx:tx + tw] = planes[i] + planes[0]
            t += 1
    raw = np.zeros((h, w), np.uint16)
    if codec != 1:
        for py in (0, 1):
            for px in (0, 1):
                raw[py::2, px::2] = live[py][px]
    else:
        g1i, g2i, ri, bi = CFA_LAYOUT[cfa]
        for plane, pos_i in zip(ordered, (g1i, g2i, ri, bi)):
            raw[pos_i // 2::2, pos_i % 2::2] = plane
    if not (flags & 1) and crc32c(raw.astype("<u2").tobytes()) != crc:
        raise ValueError("frame CRC mismatch")
    return raw, {"bit_depth": bit_depth, "cfa": cfa, "tile": tile, "rice_init": rice_init}


# ------------------------------------- optional metadata (SPEC 2.1, 2.2)

def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _cells(v, nonneg=True):
    """SPEC 2: a number or 4 numbers -> list of 4 floats, else None."""
    if _num(v):
        v = [v] * 4
    if not (isinstance(v, list) and len(v) == 4 and all(_num(x) for x in v)):
        return None
    if nonneg and min(v) < 0:
        return None
    return [float(x) for x in v]


def _levels(meta, frame_meta):
    sensor = meta.get("sensor") if isinstance(meta.get("sensor"), dict) else {}
    black = _cells(frame_meta.get("dynamic_black_level", sensor.get("black_level", 0)))
    white = frame_meta.get("dynamic_white_level", sensor.get("white_level"))
    return sensor, black, white if _num(white) else None


def _to_codes(rv, g, black, white):
    """Normalised (DNG NoiseProfile O, S) -> codes; None without levels."""
    if black is None or white is None or min(white - b for b in black) <= 0:
        return None
    rng = [white - b for b in black]
    return [o * r * r for o, r in zip(rv, rng)], [s * r for s, r in zip(g, rng)]


def _evaluate(m, iso, black, white):
    """SPEC 2.1: one model object of any type at the frame's iso -> codes."""
    if not isinstance(m, dict):
        return None
    kind = m.get("type", "single")
    units = m.get("units", "codes")
    if units not in ("codes", "normalized"):
        return None
    b = _cells(m["black"]) if "black" in m else black
    if kind == "single":
        rv, g = _cells(m.get("read_var")), _cells(m.get("gain"))
    elif kind == "iso_table":
        entries = m.get("entries")
        if not (isinstance(entries, list) and entries and _num(iso)):
            return None
        rows = []
        for e in entries:
            if not isinstance(e, dict) or not _num(e.get("iso")) or (rows and e["iso"] <= rows[-1][0]):
                return None
            eb = _cells(e["black"]) if "black" in e else b
            row = (e["iso"], _cells(e.get("read_var")), _cells(e.get("gain")), eb)
            if None in row[1:]:
                return None
            rows.append(row)
        j = sum(r[0] <= iso for r in rows)
        if j == 0 or j == len(rows):
            _, rv, g, b = rows[max(j - 1, 0)]
        else:
            (i0, rv0, g0, b), (i1, rv1, g1, _) = rows[j - 1], rows[j]
            t = (iso - i0) / (i1 - i0)
            u = t * (iso + i0) / (i1 + i0) if m.get("interpolation") == "gain_iso_read_iso2" else t
            rv = [x + u * (y - x) for x, y in zip(rv0, rv1)]
            g = [x + t * (y - x) for x, y in zip(g0, g1)]
    elif kind == "generator":
        c = [_cells(m.get(k), nonneg=False) for k in ("scale_a", "scale_b", "offset_a", "offset_b")]
        top = m.get("max_analog_iso")
        if None in c or not _num(iso) or not _num(top) or top <= 0 or iso < 0:
            return None
        d = max(1.0, iso / top)
        g = [max(0.0, sa * iso + sb) for sa, sb in zip(c[0], c[1])]
        rv = [max(0.0, oa * iso * iso + ob * d * d) for oa, ob in zip(c[2], c[3])]
        units = "normalized"
    else:
        return None
    if rv is None or g is None or b is None:
        return None
    if units == "normalized":
        conv = _to_codes(rv, g, b, white)
        if conv is None:
            return None
        rv, g = conv
    src = m.get("source")
    return {"read_var": rv, "gain": g, "black": b,
            "source": src if src in ("measured", "estimated", "platform") else "platform"}


def noise_model(meta, frame_meta=None):
    """SPEC 2.1: the frame's noise model in code units, or None.

    Returns {"read_var": [4], "gain": [4], "black": [4], "source": str}."""
    frame_meta = frame_meta or {}
    sensor, black, white = _levels(meta, frame_meta)
    iso = frame_meta.get("iso")
    for m in (frame_meta.get("noise_model"), sensor.get("noise_model")):
        got = _evaluate(m, iso, black, white)
        if got:
            return got
    for prof in (frame_meta.get("noise_profile"), sensor.get("noise_profile")):
        if not isinstance(prof, list):
            continue
        if len(prof) == 1:
            prof = prof * 4
        pairs = [p for p in prof if isinstance(p, list) and len(p) == 2 and all(_num(x) for x in p)]
        if len(prof) != 4 or len(pairs) != 4 or min(min(p) for p in pairs) < 0:
            continue
        conv = _to_codes([o for _, o in pairs], [s_ for s_, _ in pairs], black, white)
        if conv is None:
            return None
        return {"read_var": conv[0], "gain": conv[1], "black": black, "source": "platform"}
    return None


def noise_variance(model, x, cell):
    """SPEC 2.1: variance in codes^2 at code x of cell 0..3."""
    return model["read_var"][cell] + model["gain"][cell] * max(0.0, x - model["black"][cell])


def hot_pixels(meta, frame_meta, width, height):
    """SPEC 2.2: sorted unique (x, y) of the frame's untrusted pixels."""
    sensor = meta.get("sensor") if isinstance(meta.get("sensor"), dict) else {}
    out = set()
    for lst in (sensor.get("hot_pixels"), (frame_meta or {}).get("hot_pixels")):
        if not isinstance(lst, list):
            continue
        for e in lst:
            if isinstance(e, list) and len(e) == 2 and all(isinstance(v, int) and not isinstance(v, bool) for v in e) \
                    and 0 <= e[0] < width and 0 <= e[1] < height:
                out.add((e[0], e[1]))
    return sorted(out, key=lambda p: (p[1], p[0]))


# ---------------------------------------------------------------- container

def chunk(fourcc: bytes, payload: bytes) -> bytes:
    return fourcc + struct.pack("<IQ", 0, len(payload)) + payload + \
        struct.pack("<I", crc32c(payload))


class Writer:
    def __init__(self, path, meta: dict):
        self.f = open(path, "wb")
        self.f.write(MAGIC + struct.pack("<HHII", *VERSION, 0, 0))
        self.f.write(chunk(b"META", json.dumps(meta, sort_keys=True).encode()))
        self.index = []
        self.frames = 0

    def _put(self, fourcc, ts, payload):
        self.index.append((fourcc, self.f.tell(), ts))
        self.f.write(chunk(fourcc, payload))

    def add_frame(self, raw, ts_ns, bit_depth, cfa, frame_meta=None, **kw):
        meta = json.dumps(frame_meta or {}, sort_keys=True).encode()
        body = struct.pack("<QqI", self.frames, ts_ns, len(meta)) + meta + \
            encode_frame(raw, bit_depth, cfa, **kw)
        self._put(b"FRAM", ts_ns, body)
        self.frames += 1

    def add_audio(self, ts_ns, fmt, channels, rate, samples: bytes, frame_count):
        self._put(b"AUDI", ts_ns, struct.pack("<qBBHII", ts_ns, fmt, channels, 0, rate,
                                              frame_count) + samples)

    def add_imu(self, sensor, samples):
        ts = samples[0][0] if samples else 0
        body = struct.pack("<B3xI", sensor, len(samples)) + b"".join(
            struct.pack("<qfff", *s) for s in samples)
        self._put(b"IMU_", ts, body)

    def add_shading(self, ts_ns, map_id, w, h, gains):
        self._put(b"LSHD", ts_ns, struct.pack("<qIHH", ts_ns, map_id, w, h) +
                  np.asarray(gains, "<f4").tobytes())

    def add_thumbnail(self, ts_ns, jpeg: bytes):
        """Preview JPEG (SPEC 1.5): upright sRGB; call before the first frame."""
        if jpeg[:2] != b"\xff\xd8":
            raise ValueError("not a JPEG")
        self._put(b"THMB", ts_ns, struct.pack("<q", ts_ns) + jpeg)

    def close(self):
        idx_off = self.f.tell()
        body = struct.pack("<I", len(self.index)) + b"".join(
            fc + struct.pack("<IQq", 0, off, ts) for fc, off, ts in self.index)
        self.f.write(chunk(b"INDX", body))
        self.f.write(struct.pack("<Q", idx_off) + TRAILER_MAGIC)
        self.f.close()


def read_thumbnail(path):
    """The take's preview JPEG, or None."""
    for fourcc, _, payload, ok in read_chunks(path):
        if fourcc == b"THMB" and ok and payload[8:10] == b"\xff\xd8":
            return payload[8:]
    return None


def read_chunks(path):
    """Yields (fourcc, offset, payload, crc_ok); recovers crashed files."""
    data = open(path, "rb").read()
    if data[:4] != MAGIC:
        raise ValueError("not a CRAW file")
    major = struct.unpack_from("<H", data, 4)[0]
    if major != VERSION[0]:
        raise ValueError(f"unsupported major version {major}")
    pos = 16
    while pos + 20 <= len(data):
        fourcc = data[pos:pos + 4]
        if fourcc == TRAILER_MAGIC[:4] and data[pos:pos + 8] == TRAILER_MAGIC:
            break
        (n,) = struct.unpack_from("<Q", data, pos + 8)
        end = pos + 16 + n
        if end + 4 > len(data):
            break  # truncated: crashed recording
        payload = data[pos + 16:end]
        (crc,) = struct.unpack_from("<I", data, end)
        yield fourcc, pos, payload, crc == crc32c(payload)
        pos = end + 4
        if fourcc == b"INDX":
            break
