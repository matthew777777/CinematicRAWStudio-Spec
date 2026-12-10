# SPDX-License-Identifier: Apache-2.0
"""Generates golden vectors: <name>.raw (u16 LE) + <name>.payload + manifest.json.

The C++ encoder must reproduce every payload byte-for-byte and the C++ decoder
must reproduce every raw frame.
"""
import hashlib
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import craw  # noqa: E402


def cases():
    rng = np.random.default_rng(20261027)
    yy, xx = np.mgrid[0:96, 0:128]
    grad = ((xx * 7 + yy * 3) % 1024).astype(np.uint16)
    yield "flat10_rggb", np.full((32, 48), 64, np.uint16), 10, 0, 128
    yield "gradient10_grbg", grad, 10, 1, 128
    yield "noise12_gbrg", rng.integers(0, 4096, (64, 80), dtype=np.uint16), 12, 2, 128
    scene = (np.clip(512 + 300 * np.sin(xx / 9.0) * np.cos(yy / 7.0)
                     + rng.normal(0, 6, xx.shape), 0, 1023)).astype(np.uint16)
    yield "scene10_bggr_tile16", scene, 10, 3, 16
    yield "edges_tile5", np.where(rng.random((22, 34)) < 0.5, 0, 65535).astype(np.uint16), 16, 0, 5
    yield "scene14_rggb_tile32", (scene.astype(np.uint32) * 16).astype(np.uint16), 14, 0, 32
    yield "live_scene10_gbrg", scene, 10, 2, 128, 2
    yield "live2_scene10_gbrg", scene, 10, 2, 128, 3, False
    yield "live2_noise12_tile20", rng.integers(0, 4096, (40, 56), dtype=np.uint16), 12, 1, 20, 3
    yield "live2_edges16_tile5", np.where(rng.random((22, 34)) < 0.5, 0, 65535).astype(np.uint16), 16, 3, 5, 3
    yield "live2pfor_scene10_gbrg", scene, 10, 2, 128, 3, False, True
    rgb = np.stack([scene[0::2, 0::2], (scene[0::2, 1::2] // 2 + scene[1::2, 0::2] // 2), scene[1::2, 1::2]], -1)
    yield "rgb_live2_scene10", craw.rgb_to_cells(rgb), 10, 4, 128, 3, False
    yield "rgb_live_scene10_tile20", craw.rgb_to_cells(rgb), 10, 4, 20, 2
    yield "live2pfor_noise12_tile20", rng.integers(0, 4096, (40, 56), dtype=np.uint16), 12, 1, 20, 3, True, True
    yield "live_nocrc10_rggb", scene[:, :64], 10, 0, 128, 2, False
    yield "live_noise12_tile20", rng.integers(0, 4096, (40, 56), dtype=np.uint16), 12, 1, 20, 2
    yield "live_edges16_tile5", np.where(rng.random((22, 34)) < 0.5, 0, 65535).astype(np.uint16), 16, 3, 5, 2

    # Escaped width nibbles, full SIMD blocks, and short edge blocks.
    for bits in (1, 13, 14, 15, 16):
        raw = np.full((18, 70), (1 << bits) // 2, np.uint16)
        raw[2, 2:6] = 0
        raw[4, 8:12] = (1 << bits) - 1
        yield f"live_width{bits}_tile32", raw, bits, bits % 4, 32, 2, False
    yield "live_zero_width", np.full((18, 70), 512, np.uint16), 10, 0, 32, 2
    yield "fast_nocrc10", scene, 10, 0, 32, 1, False

    # Compact: predictor selection, short blocks, all bit depths and CFA/RGB.
    yield "compact_scene10", scene, 10, 2, 32, 4
    yield "compact_noise12", rng.integers(0, 4096, (40, 56), dtype=np.uint16), 12, 1, 20, 4
    yield "compact_edges16", np.where(rng.random((22, 34)) < 0.5, 0, 65535).astype(np.uint16), 16, 3, 5, 4
    yield "compact_rgb", craw.rgb_to_cells(rgb), 10, 4, 20, 4, False
    yield "compact_flat", np.full((18, 70), 512, np.uint16), 10, 0, 32, 4
    for bits in (1, 14, 15, 16):
        yield f"compact_bits{bits}", np.full((18, 70), (1 << bits) - 1, np.uint16), bits, bits % 4, 32, 4


    for mode in (1, 2, 3):
        p = [[512] * 36 for _ in range(20)]
        for y in range(20):
            for x in range(36):
                p[y][x] = (128 + ((x * 17 + y * 29) % 512)) if not x or not y else craw._compact_pred(p, x, y, 512, mode)
        cells = np.repeat(np.repeat(np.array(p, dtype=np.uint16), 2, 0), 2, 1)
        yield f"compact_predictor{mode}", cells, 10, mode, 128, 4
    escape = np.full((18, 70), 32768, np.uint16)
    escape[8, 24] = 65535
    yield "compact_escape16", escape, 16, 0, 32, 4


    # Full 14-bit code range, including meaningful low bits (not RAW10 << 4).
    dcg = ((np.arange(64 * 80, dtype=np.uint32).reshape(64, 80) * 73 + 1025) & 16383).astype(np.uint16)
    dcg[0, :4] = [1024, 1025, 16368, 16383]
    for codec in (1, 2, 3, 4):
        yield f"dcg14_gbrg_codec{codec}", dcg, 14, 2, 32, codec

    # Dense: every CFA, RGB cells, short blocks and tiles, all sample widths,
    # 15/16-bit modular differences, escapes, stored tiles.
    for cfa in range(4):
        yield f"dense_scene10_cfa{cfa}", scene, 10, cfa, 128, 5, cfa != 0
    yield "dense_scene14_tile20", (scene.astype(np.uint32) * 16 + (xx * 5 + yy * 11) % 16).astype(np.uint16), 14, 2, 20, 5
    yield "dense_scene16_tile31", (scene.astype(np.uint32) * 64 + (xx * 5 + yy * 11) % 64).astype(np.uint16), 16, 1, 31, 5
    yield "dense_noise12_tile20", rng.integers(0, 4096, (40, 56), dtype=np.uint16), 12, 1, 20, 5
    yield "dense_rgb", craw.rgb_to_cells(rgb), 10, 4, 128, 5, False
    yield "dense_rgb_tile20", craw.rgb_to_cells(rgb), 10, 4, 20, 5
    yield "dense_edges16_tile5", np.where(rng.random((22, 34)) < 0.5, 0, 65535).astype(np.uint16), 16, 3, 5, 5
    yield "dense_flat", np.full((18, 70), 512, np.uint16), 10, 0, 32, 5
    yield "dense_escape16", escape, 16, 0, 32, 5
    yield "dense_dcg14_gbrg", dcg, 14, 2, 32, 5
    for bits in (1, 14, 15, 16):
        yield f"dense_bits{bits}", np.full((18, 70), (1 << bits) - 1, np.uint16), bits, bits % 4, 32, 5
    # A THMB picture (SPEC 1.5): sRGB values, 8 bit, odd height.
    ty, tx, tc = np.mgrid[0:45, 0:60, 0:3]
    picture = ((tx * 3 + ty * 2 + tc * 25 + (tx * 5 + ty * 11 + tc * 7) % 8) % 256).astype(np.uint16)
    yield "dense_thumbnail_rgb8", craw.rgb_to_cells(picture), 8, 4, 128, 5, False




def lossy_cases():
    """Live VL: name, raw, bits, cfa, tile, steps, white, frame_crc.

    <name>.decoded holds the expected decoder output."""
    rng = np.random.default_rng(20261210)
    yy, xx = np.mgrid[0:96, 0:148]

    def sensor(bits, gain, read_var, black):
        top = (1 << bits) - 1
        mean = black + (top * 1.15 - black) * (0.5 + 0.5 * np.sin(xx / 21.0) * np.cos(yy / 17.0)) ** 2
        mean[40:60, 70:110] = black + 2  # dark patch inside brighter surroundings
        noisy = mean + rng.normal(size=mean.shape) * np.sqrt(read_var + gain * (mean - black))
        return np.clip(noisy, 0, top).astype(np.uint16)

    def case(name, bits, cfa, tile, gain, read_var, black, white, q=1.0, crc=True):
        return (name, sensor(bits, gain, read_var, black), bits, cfa, tile,
                craw.noise_steps(gain, read_var, black, bits, q), white, crc)

    yield case("vl_iso50_10", 10, 2, 128, 0.0125, 0.38, 64, 1023)
    yield case("vl_iso4653_10", 10, 2, 32, 1.1633, 6.0, 64, 1023)
    yield case("vl_small_12_tile20", 12, 1, 20, 0.6, 9.0, 256, 4095, 1.5, False)
    yield case("vl_dcg14", 14, 2, 128, 0.35, 20.0, 1024, 15424)
    yield case("vl_wide_16", 16, 3, 40, 40.0, 900.0, 4096, 0)
    yield case("vl_lossless_10", 10, 0, 128, 0.0, 0.0, 64, 0)
    yield ("vl_noise_16_stored", rng.integers(0, 65536, (22, 34), dtype=np.uint16), 16, 0, 5, [(0, 2)], 0, True)
    rgb = sensor(10, 0.5, 3.0, 64)[:, :144]
    rgb[1::2, 1::2] = 0
    yield "vl_rgb_10", rgb, 10, 4, 20, craw.noise_steps(0.5, 3.0, 64, 10), 1023, True
    yield "vl_one_column", sensor(10, 0.5, 3.0, 64)[:38, :2], 10, 0, 7, craw.noise_steps(0.5, 3.0, 64, 10), 1023, True


def main(out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name, raw, bits, cfa, tile, *rest in cases():
        codec = rest[0] if rest else 1
        frame_crc = rest[1] if len(rest) > 1 else True
        pfor = rest[2] if len(rest) > 2 else False
        payload = craw.encode_frame(raw, bits, cfa, tile, codec=codec, frame_crc=frame_crc, pfor=pfor)
        back, _ = craw.decode_frame(payload)
        assert np.array_equal(back, raw), name
        (out / f"{name}.raw").write_bytes(raw.astype("<u2").tobytes())
        (out / f"{name}.payload").write_bytes(payload)
        manifest.append({"name": name, "width": raw.shape[1], "height": raw.shape[0],
                         "bit_depth": bits, "cfa": cfa, "tile": tile, "codec": codec, "frame_crc": int(frame_crc), "pfor": int(pfor),
                         "rice_init": craw.default_rice_init(bits),
                         "payload_sha256": hashlib.sha256(payload).hexdigest(),
                         "payload_size": len(payload), "raw_size": raw.nbytes})
        print(f"{name:24s} {raw.nbytes:7d} -> {len(payload):7d}  "
              f"({16 * len(payload) / raw.nbytes:.2f} bpp)")
    for name, raw, bits, cfa, tile, steps, white, frame_crc in lossy_cases():
        payload = craw.encode_frame(raw, bits, cfa, tile, codec=6, frame_crc=frame_crc, steps=steps, white=white)
        back, _ = craw.decode_frame(payload)
        limit = max([1] + [s for _, s in steps])
        assert np.abs(back.astype(int) - raw).max() <= limit // 2, name
        (out / f"{name}.raw").write_bytes(raw.astype("<u2").tobytes())
        (out / f"{name}.decoded").write_bytes(back.astype("<u2").tobytes())
        (out / f"{name}.payload").write_bytes(payload)
        manifest.append({"name": name, "width": raw.shape[1], "height": raw.shape[0],
                         "bit_depth": bits, "cfa": cfa, "tile": tile, "codec": 6, "frame_crc": int(frame_crc),
                         "pfor": 0, "white": white, "steps": " ".join(f"{a}:{b}" for a, b in steps),
                         "rice_init": craw.default_rice_init(bits),
                         "payload_sha256": hashlib.sha256(payload).hexdigest(),
                         "payload_size": len(payload), "raw_size": raw.nbytes})
        print(f"{name:24s} {raw.nbytes:7d} -> {len(payload):7d}  "
              f"({16 * len(payload) / raw.nbytes:.2f} bpp)")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent / "vectors")
