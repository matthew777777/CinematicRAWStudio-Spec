# SPDX-License-Identifier: Apache-2.0
import os
import pathlib
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "reference"))
import craw  # noqa: E402


class RoundTrip(unittest.TestCase):
    def test_all_cfa_and_depths(self):
        rng = np.random.default_rng(1)
        for bits in (8, 10, 12, 14, 16):
            for cfa in range(4):
                raw = rng.integers(0, 1 << bits, (18, 26), dtype=np.uint16)
                back, info = craw.decode_frame(craw.encode_frame(raw, bits, cfa, tile=7))
                np.testing.assert_array_equal(back, raw)
                self.assertEqual(info["cfa"], cfa)

    def test_live_codec_all_cfa_and_depths(self):
        rng = np.random.default_rng(2)
        for bits in (8, 10, 12, 14, 16):
            for cfa in range(4):
                raw = rng.integers(0, 1 << bits, (18, 38), dtype=np.uint16)
                back, info = craw.decode_frame(craw.encode_frame(raw, bits, cfa, tile=13, codec=2))
                np.testing.assert_array_equal(back, raw)

    def test_live2_codec_round_trip(self):
        rng = np.random.default_rng(3)
        for bits in (8, 10, 12, 14, 16):
            for cfa in range(4):
                raw = rng.integers(0, 1 << bits, (18, 38), dtype=np.uint16)
                back, _ = craw.decode_frame(craw.encode_frame(raw, bits, cfa, tile=13, codec=3, frame_crc=False))
                np.testing.assert_array_equal(back, raw)
        yy, xx = np.mgrid[0:40, 0:70]
        smooth = ((xx * 5 + yy * 3) % 1024 + rng.integers(0, 9, xx.shape)).astype(np.uint16)
        back, _ = craw.decode_frame(craw.encode_frame(smooth, 10, 2, tile=32, codec=3))
        np.testing.assert_array_equal(back, smooth)

    def test_rgb_frame_round_trip(self):
        rng = np.random.default_rng(4)
        rgb = rng.integers(0, 1024, (11, 17, 3), dtype=np.uint16)
        cells = craw.rgb_to_cells(rgb)
        for codec in (2, 3):
            back, info = craw.decode_frame(craw.encode_frame(cells, 10, craw.CFA_RGB, tile=7, codec=codec))
            np.testing.assert_array_equal(craw.cells_to_rgb(back), rgb)
            self.assertEqual(info["cfa"], craw.CFA_RGB)
        with self.assertRaises(ValueError):
            craw.encode_frame(cells, 10, craw.CFA_RGB, codec=1)

    def test_live_vl_error_is_bounded_by_noise(self):
        rng = np.random.default_rng(6)
        for bits, gain, read_var, black in ((10, 0.0125, 0.38, 64), (10, 1.2, 6.0, 64), (14, 0.35, 20.0, 1024)):
            top = (1 << bits) - 1
            ramp = np.linspace(black, top * 1.1, 140)[None] * np.ones((64, 1))
            sigma = np.sqrt(read_var + gain * (ramp - black))
            raw = np.clip(ramp + rng.normal(size=ramp.shape) * sigma, 0, top).astype(np.uint16)
            steps = craw.noise_steps(gain, read_var, black, bits)
            back, _ = craw.decode_frame(craw.encode_frame(raw, bits, 2, tile=32, codec=6, steps=steps, white=top))
            err = back.astype(int) - raw
            self.assertLessEqual(np.max(np.abs(err) / np.maximum(sigma, 1)), 1.01)
            self.assertLess(abs(np.mean(err / sigma)), 0.02)
            np.testing.assert_array_equal(back[raw == top], top)  # clipping survives
            again, _ = craw.decode_frame(craw.encode_frame(raw, bits, 2, tile=32, codec=6))
            np.testing.assert_array_equal(again, raw)  # no step table = lossless

    def test_live_vl_rejects_bad_tables(self):
        raw = np.zeros((4, 4), np.uint16)
        for steps in ([(5, 2), (5, 3)], [(1024, 2)], [(0, 0)], [(0, 4096)]):
            with self.assertRaises(ValueError):
                craw.encode_frame(raw, 10, 0, codec=6, steps=steps)

    def test_noise_model_resolution(self):
        table = {"type": "iso_table", "source": "measured",
                 "entries": [{"iso": 100, "read_var": 1.0, "gain": [0.1] * 4},
                             {"iso": 400, "read_var": 4.0, "gain": [0.4] * 4}]}
        meta = {"sensor": {"black_level": [64] * 4, "white_level": 1023,
                           "noise_profile": [[1e-3, 1e-6]] * 4, "noise_model": table}}
        own = {"iso": 200, "noise_model": {"read_var": [2, 2, 2, 3], "gain": 0.5, "black": 60}}
        m = craw.noise_model(meta, own)  # single, type absent
        self.assertEqual(m["read_var"], [2, 2, 2, 3])
        self.assertEqual(m["black"], [60] * 4)
        self.assertAlmostEqual(craw.noise_variance(m, 160, 3), 3 + 0.5 * 100)
        m = craw.noise_model(meta, {"iso": 200})  # take's ISO table
        self.assertAlmostEqual(m["read_var"][0], 2.0)
        self.assertAlmostEqual(m["gain"][0], 0.2)
        self.assertEqual(m["source"], "measured")
        self.assertEqual(craw.noise_model(meta, {"iso": 50})["read_var"][0], 1.0)
        self.assertEqual(craw.noise_model(meta, {"iso": 800})["gain"][0], 0.4)
        m = craw.noise_model(meta, {"noise_model": {"read_var": -1, "gain": 1}})  # malformed, no iso: profile
        self.assertEqual(m["source"], "platform")
        self.assertAlmostEqual(m["gain"][0], 1e-3 * 959)
        self.assertAlmostEqual(m["read_var"][0], 1e-6 * 959 ** 2)
        m = craw.noise_model(meta, {"iso": 100, "noise_model": {"type": "spline"}})  # unknown type ignored
        self.assertEqual(m["read_var"][0], 1.0)
        m = craw.noise_model(meta, {"noise_model": "x", "noise_profile": [[2e-3, 0.0]]})  # frame profile first
        self.assertAlmostEqual(m["gain"][3], 2e-3 * 959)
        self.assertIsNone(craw.noise_model({"sensor": {}}, {"iso": 100}))

    def test_noise_model_iso2_interpolation(self):
        for interp, rv in (("gain_iso_read_iso2", 2.25e-6), ("cubic", 2.5e-6), (None, 2.5e-6)):
            table = {"type": "iso_table", "units": "normalized",
                     "entries": [{"iso": 100, "read_var": 1e-6, "gain": 1e-4},
                                 {"iso": 200, "read_var": 4e-6, "gain": 2e-4}]}
            if interp:
                table["interpolation"] = interp
            meta = {"sensor": {"black_level": 0, "white_level": 1, "noise_model": table}}
            for iso, want_rv, want_g in ((150, rv, 1.5e-4), (50, 1e-6, 1e-4), (200, 4e-6, 2e-4), (400, 4e-6, 2e-4)):
                m = craw.noise_model(meta, {"iso": iso})
                self.assertAlmostEqual(m["read_var"][0], want_rv, places=15, msg=(interp, iso))
                self.assertAlmostEqual(m["gain"][2], want_g, places=15, msg=(interp, iso))

    def test_noise_model_generator_and_units(self):
        gen = {"type": "generator", "scale_a": [2e-6] * 4, "scale_b": -1e-5, "offset_a": [1e-12] * 4,
               "offset_b": 2e-7, "max_analog_iso": 800}
        meta = {"sensor": {"black_level": 64, "white_level": 1023, "noise_model": gen}}
        r = 1023 - 64
        for iso, d in ((400, 1.0), (1600, 2.0)):
            m = craw.noise_model(meta, {"iso": iso})
            self.assertAlmostEqual(m["gain"][1], (2e-6 * iso - 1e-5) * r)
            self.assertAlmostEqual(m["read_var"][2], (1e-12 * iso * iso + 2e-7 * d * d) * r * r)
        self.assertEqual(craw.noise_model(meta, {"iso": 1})["gain"][0], 0.0)  # clamped at 0
        self.assertIsNone(craw.noise_model(meta, {}))  # needs the frame's iso
        m = craw.noise_model(meta, {"noise_model": {"units": "normalized", "read_var": 1e-6, "gain": 1e-3}})
        self.assertAlmostEqual(m["gain"][0], 1e-3 * r)
        self.assertAlmostEqual(m["read_var"][0], 1e-6 * r * r)

    def test_hot_pixels_union(self):
        meta = {"sensor": {"hot_pixels": [[3, 1], [0, 0], [99, 0], "x"]}}
        got = craw.hot_pixels(meta, {"hot_pixels": [[1, 1], [3, 1], [True, 0]]}, 8, 4)
        self.assertEqual(got, [(0, 0), (1, 1), (3, 1)])
        self.assertEqual(craw.hot_pixels({}, None, 8, 4), [])

    def test_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            craw.encode_frame(np.full((4, 4), 1024, np.uint16), 10, 0)

    def test_corruption_detected(self):
        raw = np.arange(16 * 16, dtype=np.uint16).reshape(16, 16) % 1024
        p = bytearray(craw.encode_frame(raw, 10, 0))
        p[-1] ^= 0x55
        with self.assertRaises(Exception):
            craw.decode_frame(bytes(p))

    def test_thumbnail(self):
        jpeg = b"\xff\xd8 picture \xff\xd9"
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.craw")
            for embed in (False, True):
                w = craw.Writer(path, {})
                if embed:
                    w.add_thumbnail(5, jpeg)
                    with self.assertRaises(ValueError):
                        w.add_thumbnail(5, b"png")
                w.add_frame(np.zeros((4, 4), np.uint16), 5, 10, 0)
                w.close()
                self.assertEqual(craw.read_thumbnail(path), jpeg if embed else None)

    def test_container_and_recovery(self):
        raw = (np.arange(32 * 32, dtype=np.uint16).reshape(32, 32) * 3) % 1024
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.craw")
            w = craw.Writer(path, {"sensor": {"width": 32, "height": 32}})
            w.add_shading(0, 1, 2, 2, [1.0] * 16)
            for i in range(3):
                w.add_frame(raw, i * 33_333_333, 10, 0, {"iso": 100})
            w.add_audio(0, 2, 2, 48000, b"\0" * 64, 8)
            w.add_imu(1, [(0, 0.1, 0.2, 0.3), (5_000_000, 0.0, 0.0, 0.0)])
            w.close()
            kinds = [c[0] for c in craw.read_chunks(path)]
            self.assertEqual(kinds, [b"META", b"LSHD", b"FRAM", b"FRAM", b"FRAM",
                                     b"AUDI", b"IMU_", b"INDX"])
            data = open(path, "rb").read()
            open(path, "wb").write(data[: len(data) // 2])  # simulated crash
            got = [c for c in craw.read_chunks(path)]
            self.assertTrue(all(c[3] for c in got))
            self.assertGreaterEqual(len(got), 2)


if __name__ == "__main__":
    unittest.main()
