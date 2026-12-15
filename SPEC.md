# Cinematic RAW Studio (.CRAW) — Format Specification v0.2 (draft)

## Reader's guide

This document defines the bytes and metadata stored in a `.craw` file. It is the technical contract for people implementing a compatible writer or reader; it is not an end-user tutorial.

- **Normative rules:** the requirements in this document define this draft format. When wording is ambiguous, the Python reference implementation at `reference/craw.py` is the project tie-breaker.
- **Compatibility:** this is draft version 0.2, not a frozen 1.0 standard. Do not reuse an assigned codec ID for a different payload syntax. Review container-version changes for reader compatibility.
- **Lossless versus lossy:** codec IDs 1–5 are lossless; codec 6 is lossy. IDs 1, 2 and 4 are deprecated but remain part of the reader compatibility set.
- **Related documents:** [Getting started](GETTING_STARTED.md) explains how to use the tools; [codec evidence](BENCHMARKS.md) explains the measured tradeoffs.

The specification below is intentionally precise. Keep its field sizes, offsets, endianness, checksums and codec bitstream rules intact when implementing a reader or writer.

SPDX-License-Identifier: Apache-2.0

Status: **draft**, not yet frozen as v1.0. Every rule here is normative; the
Python reference in `reference/craw.py` is the tiebreaker. Implemented codec IDs
1–6 have golden vectors; an incompatible codec syntax
requires a new ID, not reassignment of an existing ID. An incompatible container
revision requires an explicit version/reader compatibility review. Minor changes
remain additive as described in §1.1.

Codec registry and performance evidence: [BENCHMARKS.md](BENCHMARKS.md).
Display names for IDs 1/2/3/4/5/6 are Balanced — Legacy / Live v1 — Legacy / Live /
Compact — Legacy / Dense / Live VL. Codec 6 is lossy; all others are lossless.
Codecs 1, 2 and 4 are deprecated: decoders must support them, new recordings
should use 3, 5 or 6. ID 0 is never valid in a file.
Historical names Fast / Live v1 / Live v2 / Compact remain
aliases; IDs and payload syntax are unchanged. Future rANS has no assigned ID.

All integers are little-endian. `u8/u16/u32/u64` unsigned, `i64` signed,
`f32` IEEE-754 binary32. CRC32C is the Castagnoli CRC (poly `0x82F63B78`,
reflected, init `0xFFFFFFFF`, final xor `0xFFFFFFFF`).

---

## 1. File layout

```
FileHeader          16 bytes
Chunk*              any order after META, see 1.3
INDX chunk          last chunk
Trailer             16 bytes
```

### 1.1 FileHeader

| off | type    | field                                  |
|-----|---------|----------------------------------------|
| 0   | u8[4]   | magic `"CRAW"`                         |
| 4   | u16     | major version = 0                      |
| 6   | u16     | minor version = 2                      |
| 8   | u32     | flags (0; reserved)                    |
| 12  | u32     | reserved, 0                            |

A reader rejects files whose major version it does not know. Minor-version
bumps only add chunk types or JSON keys.

### 1.2 Chunk

| off | type   | field                                         |
|-----|--------|-----------------------------------------------|
| 0   | u8[4]  | fourcc                                        |
| 4   | u32    | flags (0; reserved)                           |
| 8   | u64    | payload size `n`                              |
| 16  | u8[n]  | payload                                       |
| 16+n| u32    | CRC32C of payload                             |

Readers **skip** unknown fourccs (forward compatibility) and report CRC
mismatches per chunk without aborting the whole file.

### 1.3 Chunk types

| fourcc | count       | payload                                     |
|--------|-------------|---------------------------------------------|
| `META` | 1, first    | UTF-8 JSON, static metadata (§2)            |
| `FRAM` | per frame   | §3                                          |
| `LSHD` | on change   | lens shading / vignetting map (§4)          |
| `AUDI` | many        | audio block (§5)                            |
| `IMU_` | many        | gyro / accelerometer block (§6)             |
| `THMB` | 1 or more   | preview picture (§1.5)                      |
| `INDX` | 1, last     | seek index (§7)                             |

### 1.4 Trailer

| off | type  | field                           |
|-----|-------|---------------------------------|
| 0   | u64   | file offset of the INDX chunk   |
| 8   | u8[8] | `"CRAWEND\0"`                   |

A file without a valid trailer is a crashed recording; readers recover it by
scanning chunks forward from offset 16 and stopping at the first truncated
or corrupt chunk.

### 1.5 THMB (preview picture)

```
i64  timestamp_ns      of the frame shown
u8[] picture           JPEG or CRAW RGB, to end of chunk
```

Lets galleries and file browsers show a take without decoding RAW. The picture is
sRGB and already upright: readers apply no orientation. Its first bytes give the form:

- `FF D8`: a JPEG, baseline, 8-bit, 3 components. Any image library reads it.
- `01`-`06`: a codec payload (§3) with `cfa = 4` (§3.8) and `bit_depth = 8`. The
  samples are the sRGB values 0-255 themselves, without a black level. Any CRAW
  decoder returns them, so no JPEG library is needed. Codec 5 is recommended.

Readers skip a form they do not know. A writer may store both for the same frame,
the JPEG first.

- Writers should store one THMB **between META and the first FRAM**. A reader
  then finds it by walking chunks from offset 16 and can stop at the first
  `FRAM`, without seeking or reading the index. 480 pixels on the long side is
  enough (about 30 KB as JPEG, 200-300 KB as lossless CRAW RGB).
- More THMB chunks may follow for scrubbing. The first one represents the take.
- It is optional: takes without one need a frame decoded. Readers must accept a
  THMB anywhere after META, and ignore one with a bad CRC.

The app that records makes the picture. CRAW libraries store and return a JPEG
unchanged, and encode and decode the CRAW RGB form. `examples/android/CrawPreview.kt` is a complete reader in one file.

---

## 2. META (static metadata, JSON)

Self-describing: no external camera database. Keys (unknown keys ignored):

```json
{
  "generator": "CinematicRAWStudio-Encoder 0.1.0",
  "camera": {"make": "...", "model": "...", "camera_id": "0"},
  "sensor": {
    "width": 4080, "height": 3060, "bit_depth": 10,
    "cfa": "RGGB",
    "black_level": [64, 64, 64, 64], "white_level": 1023,
    "active_array": [0, 0, 4080, 3060],
    "color_matrix1": [[n, d], ... 9], "color_matrix2": [...],
    "forward_matrix1": [...], "forward_matrix2": [...],
    "calibration1": [...], "calibration2": [...],
    "illuminant1": 21, "illuminant2": 17,
    "noise_profile": [[S, O], [S, O], [S, O], [S, O]],
    "noise_model": {"type": "iso_table", "entries": [...]},
    "hot_pixels": [[x, y], ...],
    "timestamp_source": "REALTIME"
  },
  "lens": {
    "intrinsics": [fx, fy, cx, cy, s],
    "distortion": [k1, k2, k3, p1, p2],
    "distortion_reference": [x, y, w, h],
    "pose_rotation": [x, y, z, w],
    "pose_translation": [x, y, z],
    "pose_reference": "PRIMARY_CAMERA",
    "focal_lengths": [..], "apertures": [..],
    "facing": "BACK"
  },
  "video": {"fps_num": 30, "fps_den": 1, "timecode_start": "00:00:00:00"},
  "audio": {"sample_rate": 48000, "channels": 2, "format": "F32"}
}
```

Rationals are `[numerator, denominator]` pairs as in DNG. Camera2 key names map
1:1: `LENS_INTRINSIC_CALIBRATION`, `LENS_DISTORTION`,
`LENS_DISTORTION_MAXIMUM_RESOLUTION`, `LENS_POSE_*`, `SENSOR_*`.

The keys of §2.1 and §2.2 are optional, in META and in per-frame JSON. They
describe the samples and never change how a payload decodes. A reader ignores a
value that is malformed (wrong type or length, negative or non-finite numbers)
as if it were absent, and never rejects a file or frame because of one.

Per-cell arrays have 4 entries in cell order `(0,0), (0,1), (1,0), (1,1)` of
the stored frame, the plane order of §3.11; for `cfa = 4` that is R, G, B,
unused (§3.8). A single number stands for the same value in all 4 cells.

### 2.1 Noise model

Noise variance, in squared codes, of a sample with code `x` in cell `i` is

```
var(x, i) = read_var[i] + gain[i] * max(0, x - black[i])
```

`read_var` (codes²) is the signal-independent part, `gain` (codes per code above
black) the shot-noise part. Both depend on the sensor gain, so a take whose ISO
changes (video with auto exposure, bracketing) needs a model that follows the
frame's `iso`. A noise model is an object of one of three types:

```json
{"type": "single",    "read_var": [..4], "gain": [..4]}
{"type": "iso_table", "entries": [{"iso": 100, "read_var": [..4], "gain": [..4]}, ...]}
{"type": "generator", "scale_a": [..4], "scale_b": [..4],
                      "offset_a": [..4], "offset_b": [..4], "max_analog_iso": 800}
```

- **`single`** (also when `type` is absent): one model, for frames of one
  gain, e.g. the model a codec 6 frame was rounded with.
- **`iso_table`**: models measured at several ISOs (as PhotonCamera's
  per-device tables), `iso` strictly increasing. For a frame's `iso`,
  `read_var` and `gain` are interpolated linearly in `iso` between the two
  nearest entries, and taken from the end entry outside the table. The
  optional key `interpolation: "gain_iso_read_iso2"` interpolates `read_var`
  linearly in `iso^2` instead, as `generator` predicts below the analog limit.
  Between entries `L < H` at `iso = I`:

  ```
  t = (I - L) / (H - L)            gain
  u = t * (I + L) / (H + L)        read_var  (= (I^2 - L^2) / (H^2 - L^2))
  ```

  Readers treat an absent or unknown `interpolation` as linear. Between
  entries that carry their own `black`, the lower entry's `black` applies.
  Example: entries at ISO 100 and 200 with normalised `(S, O)` of
  `(1e-4, 1e-6)` and `(2e-4, 4e-6)` give `(1.5e-4, 2.25e-6)` at ISO 150
  (linear: `(1.5e-4, 2.5e-6)`). Writers that know a gain switch should put an
  entry on each side of it.
- **`generator`**: coefficients of the Android camera noise modeler
  (CameraITS `dng_noise_model`), which fit `SENSOR_NOISE_PROFILE` as a
  function of sensitivity. With `d = max(1, iso / max_analog_iso)`:

  ```
  S = max(0, scale_a * iso + scale_b)
  O = max(0, offset_a * iso^2 + offset_b * d^2)
  ```

  `S`, `O` are normalised as in rule 3 below. The modeler lists channels R,
  Gr, Gb, B: writers reorder them to cell order by the CFA.

`iso_table` and `generator` need the frame's `iso`; without it they give no
model. Common optional keys:

- `units`: `"codes"` (default) or `"normalized"`: values for signal scaled to
  0..1 as DNG `NoiseProfile`, `read_var` = O and `gain` = S, converted with
  rule 3. `generator` is always normalised.
- `black`: defaults to the frame's black level (`dynamic_black_level`,
  else META `black_level`).
- `source`: `"measured"` (calibrated from dark and flat frames of this
  device), `"estimated"` (fitted from recorded frames), or `"platform"` (taken
  from the camera API or a generic default, not from this device's data).
  Readers treat absent and unknown values as `"platform"`.

An entry of `iso_table` may carry its own `black`; `units`, `source` and
`interpolation` belong to the model. Coefficients of `generator` may be negative; every other value
must be at least 0. Readers ignore a model with an unknown `type`.

A reader finds the model of a frame in this order and uses the first that is
present and gives a valid result:

1. per-frame `noise_model`: the model of that frame, any type.
2. META `sensor.noise_model`: the take's model, usually `iso_table` or
   `generator`, evaluated at the frame's `iso`.
3. per-frame `noise_profile`, else META `sensor.noise_profile` (Camera2
   `SENSOR_NOISE_PROFILE`, DNG `NoiseProfile`): per cell `[S, O]` for signal
   normalised to 0..1, or one pair for all cells. In codes `gain = S * R` and
   `read_var = O * R^2` with `R = white - black` of that cell (frame levels,
   else META). Its source is `"platform"`.

Writers should store a per-frame `single` model with every codec 6 frame that
has a step table: the model the encoder built that table from (§3.11). The
decoded samples of such a frame carry about `step^2 / 12` more variance than the
model states; denoisers may add it. DNG export writes the model of each frame
back as `NoiseProfile` with the inverse of rule 3, one pair per colour plane R,
G, B (green: the mean of its two cells).

### 2.2 Hot pixels

`hot_pixels` lists samples whose values cannot be trusted: hot, stuck or dead
pixels. Each entry is `[x, y]`, the column and row in the frame as readers
present it: mosaic samples for `cfa` 0-3, RGB pixels for `cfa = 4` (all three
samples). Coordinates count from the top-left of the stored frame, after any
crop or binning, as for LSHD (§4).

- META `sensor.hot_pixels` applies to every frame of the take.
- Per-frame `hot_pixels` lists further pixels for that frame only, e.g. ones
  that appear as the sensor warms up. The pixels of a frame are the union of
  both lists. Readers ignore entries outside the frame and duplicates.
- Writers should sort entries by row, then column, and list single pixels;
  a defective row or column is better described by the camera vendor's own key.

Encoders store the samples unchanged: codecs 1-5 stay lossless, and codec 6
quantises listed pixels like any other. Encoders that estimate noise (§2.1,
§3.5) should leave the listed pixels out. Decoders return the stored samples;
correcting them is up to the application, for instance replacing each with the
median of its same-cell neighbours two samples away. DNG export of a mosaic
writes the union as an optional `FixBadPixelsList` opcode in `OpcodeList1`.

---

## 3. FRAM

```
u64  frame_index
i64  timestamp_ns          SENSOR_TIMESTAMP, clock per META.timestamp_source
u32  meta_len
u8[meta_len]  per-frame JSON (exposure_ns, iso, frame_duration_ns,
              focus_distance, aperture, dynamic_black_level, dynamic_white_level,
              awb_gains, ccm, ois_samples, lshd_ref, noise_model (§2.1),
              hot_pixels (§2.2), ...)
u8[]          codec payload (§3.1), to end of chunk
```

### 3.1 CRAW Balanced (codec id 1; historical name "CRAW-Fast")

```
u8   codec_id = 1
u8   bit_depth        1..16; every sample < 2^bit_depth
u8   cfa              0 RGGB, 1 GRBG, 2 GBRG, 3 BGGR, 4 RGB cells (§3.8)
u8   flags            bit 0: frame CRC omitted; other bits reserved (zero)
u32  width            even
u32  height           even
u16  tile             tile edge in plane samples (default 128)
u16  rice_init        initial A of every context (noise class, §3.5)
u32  frame_crc        CRC32C of the raw samples as u16 LE, row-major
u32  tile_count       ceil(W/2/tile) * ceil(H/2/tile)
u32  tile_offset[tile_count + 1]   relative to start of tile data
u8[] tile data
```

### 3.2 Planes

The frame is split into four half-resolution planes by position:
`P[py][px][y][x] = raw[2y+py][2x+px]`. The CFA code names which positions
are green (`G1` = first green in row-major order of the 2x2 cell, `G2` the
other) and which are R and B. Coding order and transform:

| coded plane | value         |
|-------------|---------------|
| 0           | G1            |
| 1           | G2 − G1       |
| 2           | R − G1        |
| 3           | B − G1        |

(at equal plane coordinates). The transform is exactly invertible.

### 3.3 Tiles

Plane space (W/2 × H/2) is cut row-major into `tile × tile` tiles; edge tiles
are smaller. A tile covers the same rectangle in all four planes. Each tile is
independently decodable:

```
u8  mode    0 = coded, 1 = stored
mode 0: one bit stream (§3.4) containing planes 0,1,2,3 in order
mode 1: the tile's raw samples, plane order G1,G2,R,B (untransformed),
        row-major, u16 LE each
```

An encoder must choose `stored` whenever coding would not be smaller.

### 3.4 Prediction and entropy coding

Per coded plane, samples in raster order inside the tile. Neighbours inside
the tile only: `a` left, `b` up, `c` up-left.

- first sample of the tile: `pred = 2^(bit_depth-1)` for plane 0, else `0`
- first row (x>0): `pred = a`
- first column (y>0): `pred = b`
- otherwise MED: `c >= max(a,b) → min(a,b)`, `c <= min(a,b) → max(a,b)`,
  else `a + b − c`

Residual `e = v − pred`, zigzag `u = e >= 0 ? 2e : −2e − 1`.

**Block-adaptive Golomb-Rice.** Each row of a tile plane is cut into blocks of
16 samples (the last may be shorter, length `n`). Let `S(y, bx)` be the sum of
`u` over block `bx` of row `y`. The Rice parameter of a block is derived only
from already-coded blocks, so it costs no bits:

```
up   = S(y-1, bx) * 16 / n        (integer division; y > 0 only)
left = S(y, bx-1)                 (bx > 0 only; always a full block)
s    = up + left       if both exist
       2 * up          if only up
       2 * left        if only left
       rice_init * 32  if neither
v = (s * 11) >> 4
k = min(bit_length((v >> 5) + 1) − 1, 16)
```

Code word per sample, MSB-first bits:
- `q = u >> k`; if `q < 24`: `q` zero bits, one `1` bit, then low `k` bits of `u`
- else escape: 24 zero bits, one `1` bit, then `u` in 24 bits

Planes 0..3 of a tile follow each other in one bit stream, which is
zero-padded to a byte boundary at the end of the tile.

Rationale (non-normative): with no per-sample adaptive state the encoder has
no serial dependency and vectorises; on real phone footage it costs <5 % vs
per-pixel context adaptation (4.97 vs 4.75 bpp binned, 3.62 vs 3.67 full-res).

### 3.5 Noise class

`rice_init` primes the coder for the expected noise. Encoders should derive it
from the sensor noise profile and ISO; v0.1 reference uses
`max(1, 2^(bit_depth-8)) * 4`. Any value 1..65535 decodes correctly.

### 3.6 CRAW Live v1 — Legacy (codec id 2; historical name CRAW-Live)

CRAW-Live is lossless fixed-width block packing. It uses the header and tile
index in §3.1 with `codec_id = 2`. `rice_init` is present but unused. Both
codecs may omit the raw-sample CRC: set flag bit 0 and write `frame_crc = 0`.
The container chunk CRC32C remains mandatory and must be checked before
using a frame without its own CRC. Standalone payloads without that CRC
provide structural validation only.

Tiles use the geometry in §3.3. There is no colour transform. Cell order is
`(py,px) = (0,0), (0,1), (1,0), (1,1)`, independent of CFA. A tile is:

```
u8 mode                  0 = coded, 1 = stored
mode 0:
    u32 width_bytes      byte length of the width-nibble stream
    u8[width_bytes] widths
    u8[] packed_blocks
mode 1:
    u16[4 * tw * th] raw samples, LE, cell order, each cell row-major
```

For mode 0, visit tile rows `y = 0..th-1`, then the four cells in order,
then blocks of 16 samples across that cell row. The last block has
`n = min(16, tw-x0)` samples. Prediction uses samples inside this tile only:

- `x = 0, y = 0`: `pred = 2^(bit_depth-1)` for every cell;
- `x = 0, y > 0`: the first sample of the preceding row of the same cell;
- `x > 0`: the preceding sample of the same cell row, including across blocks.

Compute `e = sample - pred` and `u = e >= 0 ? 2e : -2e-1`.
The block width is `w = bit_length(max(u))`, with `bit_length(0) = 0`.
Widths range from 0 through 17. Emit a width below 15 as one nibble;
otherwise emit nibbles `15, w-15`. Nibbles are packed low nibble first;
zero-pad an unused high nibble in the final byte.

Pack the block's `n` unsigned residuals in sample order, each using `w`
bits, least-significant bit first. Start each block at a byte boundary and
zero-pad its final byte. Width zero emits no block data and reconstructs
all samples from their predictors. Widths and packed blocks are separate
streams, each following the traversal order above. Reconstruct signed
residuals as `u & 1 ? -(u+1)/2 : u/2`, then add the predictor.

Choose stored mode when the coded body (the 4-byte width length, width
stream and packed blocks) is not smaller than `8 * tw * th` bytes.
Larger tiles are already representable through the header; changing the
16-sample block length requires a new codec definition.

### 3.7 CRAW Live (codec id 3; historical name CRAW-Live v2)

Codec 3 has the tile layout, traversal order, stored mode, header and CRC
rules of §3.6, with two changes: the predictor, and the block header (which
can describe a patched block).

**Prediction** (cell plane, samples inside this tile only; `L` left, `U` up,
`UL` up-left, `UR` up-right in the same cell):

- `y = 0`: `pred = 2^(bit_depth-1)` for `x = 0`, otherwise `L`;
- `y > 0, x = 0`: `pred = U`;
- `y > 0, x > 0`: `pred = (L + U + UL + UR + 2) >> 2`, where `UR = U` in
  the tile's last column.

Residuals `u` are zigzagged as in §3.6.

**Blocks** (16 samples; the last block of a row has `n = min(16, tw-x0)`).
The first nibble `t` of a block selects its form:

- `t = 0..13`: plain block of width `w = t`;
- `t = 15`: plain block of width `w = 14 + next nibble` (14..29);
- `t = 14`: patched block. Nibbles follow: `k` (as `w` in §3.6: below 15
  directly, else `15, k-15`), `ne` (exception count, 1..15), `hb` (same
  coding as `k`), then `ne` sample indices `0..n-1`.

Plain block data: `n` values of `w` bits, LSB first, byte-aligned (§3.6).
Patched block data: the low `k` bits of all `n` values, byte-aligned, then
the `ne` high parts (`u >> k`) of `hb` bits each, in index order,
byte-aligned. A sample's residual is `low | high << k` for listed indices and
`low` otherwise.

Encoders choose the form; any choice decodes. The reference encoder emits
patched blocks only on request (they save 0.2-0.5 % on real footage for
about twice the encode time) and otherwise always emits the plain form.

### 3.8 RGB frames (cfa = 4)

A frame may carry a demosaiced RGB image instead of a colour mosaic, e.g.
for binned recording, where a half-resolution mosaic would have to be
demosaiced a second time and show colour fringes. An RGB image of
`W x H` pixels is stored as a cell frame of `width = 2W`, `height = 2H`:
cell `(0,0)` holds R, `(0,1)` G, `(1,0)` B and `(1,1)` is unused and must be
zero. Sample values, `bit_depth`, black and white levels have the same
meaning as for the sensor mosaic (black-level offset included).

Codecs 2 to 6 may carry `cfa = 4` (codec 5 predicts across its planes, §3.10;
the others code each cell position as an independent plane).
Readers present the frame as `W x H` RGB; DNG export uses
PhotometricInterpretation LinearRaw (34892) with three samples per pixel.

### 3.9 CRAW Compact — Offline (codec id 4; historical name CRAW-Compact)

Uses the common frame header, tile geometry and offset table (§3.1) with
`codec_id = 4`. `rice_init` is unused. Raw frame CRC and flag bit 0 have the
same meaning as codecs 1–3. Bayer and RGB cells are supported. Every tile is
independent; four planes are in cell position order `(0,0),(0,1),(1,0),(1,1)`.
No colour difference transform is applied. Codec 4 targets offline compaction;
it is not a real-time recording codec.

Stored tile: `u8 mode=1`, followed by four planes of `tw*th` little-endian
u16 samples. This is identical to stored Live tiles in cell order.

Coded tile:

```
u8 mode = 0
u8 predictor = 0..3
u8 k_nibbles[ceil(block_count/2)]
u8 rice_bits[]
```

`block_count = 4 * th * ceil(tw/16)`. Iterate plane, then row, then blocks
of up to 16 samples, left to right; blocks never cross rows. One `k` nibble
(0..15) per block, low nibble first in each byte. No escaped nibble values.
Rice codewords follow this same sample order in a single MSB-first bitstream,
with zero padding only at the end of the tile. There is no block alignment.

For every plane, predict the top-left sample as `1 << (bit_depth-1)`, other
top-row samples as left, and other left-column samples as up. Interior
prediction uses original/reconstructed samples `L,U,UL,UR`; at the right edge,
replace `UR` by `U`:

| predictor | interior prediction |
|-----------|---------------------|
| 0 | `(L + U + UL + UR + 2) >> 2` |
| 1 | MED from §3.4 |
| 2 | `(L + U + 1) >> 1` |
| 3 | `(2*L + U + UR + 2) >> 2` |

All sums use at least 32 bits. Zigzag the signed residual as in §3.4.
Let `q = u >> k`. For `q < 24`, write `q` zero bits, one bit, then the low
`k` bits of `u` (MSB first). Otherwise write 24 zeros, one bit, then `u` in
24 bits (not just its remainder). This is the same escape syntax as codec 1.
Decoders reject unknown tile modes/predictors, truncation and reconstructed
samples outside the declared bit depth; RGB's unused cell remains zero.

Canonical encoder: for each predictor and block, minimize the exact sum of
codeword lengths over all `k` in 0..15, including 49-bit escapes. Break ties
in favour of the smallest `k`. Select the predictor minimizing the tile's
summed codeword lengths, breaking ties in favour of the lowest predictor id.
Use stored mode if coded size (including both header bytes, k nibbles and
final padding) is greater than or equal to stored size. This deterministic
choice is required for byte-identical conformance; decoders accept any legal
choice. Existing codecs 1, 2 and 3 are unchanged.

Desktop tools may mix codec ids per frame. `craw compact in.craw out.craw`
retains an original frame payload when re-encoding would not reduce its
size, preserves its frame record and all ancillary chunks, and builds a new
index. This policy does not change codec 4's canonical encoder.

### 3.10 CRAW Dense (codec id 5)

Lossless. Uses the header, tile geometry, offset table, flags and raw frame CRC
of §3.1 with `codec_id = 5`; `rice_init` seeds the first row (below). All CFA
codes are allowed. Planes are coded in the order G1, G2, R, B of §3.2, without a
colour transform. For `cfa = 4` (§3.8) the order is G `(0,1)`, unused `(1,1)`,
R `(0,0)`, B `(1,0)`; the unused plane is all zero and is not coded at all.

```
u8 mode = 0                  coded
i8 weights[]                 G1: 5, G2: 9 (absent for cfa = 4), R: 7, B: 7
u32 len[3]                   bytes in streams 0, 1 and 2
u8[] streams                 streams 0..3; stream 3 runs to the end of the tile

u8 mode = 1                  stored: as §3.6
```

**Prediction.** Samples of the same tile only; coordinates outside the tile are
clamped to it. `P` is the current plane. The first sample is predicted as
`2^(bit_depth-1)`, the rest of row 0 from the left, the rest of column 0 from
above. Every other sample uses

```
pred = U + ((sum(weights[i] * tap[i]) + 32) >> 6)        arithmetic shift
```

where `U = P[y-1][x]` and each tap is the difference below, reduced modulo 2^16
to a signed 16-bit value:

| taps | value |
|---|---|
| 0-4, all planes | `P[y][x-1]-U`, `P[y-1][x-1]-U`, `P[y-1][x+1]-U`, `P[y-2][x]-U`, `P[y][x-2]-U` |
| 5-8, G2 | `G1[y][x+d]-U`, `G1[y][x+d+1]-U`, `G1[y+1][x+d]-U`, `G1[y+1][x+d+1]-U`; `d = -1` if G1 is in column 1 of the cell, else 0 |
| 5-6, R and B | `g[y][x]-g[y-1][x]`, `g[y][x]-g[y][x-1]` |

`g = (sum of the four greens that touch the sample in the mosaic + 1) >> 1`; for
`cfa = 4` it is twice the G sample. G1 and G2 are complete before R and B, so
greens below and to the right are available.

The residual is taken modulo `2^bit_depth`: `e = (sample - pred) mod 2^bit_depth`
as a signed `bit_depth`-bit value, zigzagged to `u` as in §3.4. A decoder computes
`sample = (pred + e) mod 2^bit_depth`.

**Rice parameter.** Let `m = min((u + 1) >> 1, 2047)` and
`A(p,y,x) = 2*m[x] + m[x-1] + m[x+1]` over row `y` of plane `p`, with `x` clamped to
the tile. Then, with `own = A(p, y-1, x)`:

| plane | `other` |
|---|---|
| G1 | `A(G1, y-2, x)`; `own` when `y = 1` |
| G2 | `(A(G1,y,x) + A(G1,min(y+1,th-1),x) + 1) >> 1` |
| R | `A(G2, y, x)` |
| B | `(A(R,y,x) + A(G2,y,x) + 1) >> 1` |

For `cfa = 4` read G1 for G2. `s = own + other`, or `2 * other` in row 0; in row 0
of G1 `s = rice_init`. `k = min(max(bit_length((3*s + 12) >> 4) - 1, 0), 11)`.
Every `k` of a row is therefore known before the row is read.

**Codes.** Stream `(x >> 4) mod 4` holds sample `x`; within a stream, samples
follow plane, row and `x` order. Streams are LSB-first. With `q = u >> k`: for
`q < 24`, `q` zero bits, a one, then the low `k` bits of `u`; otherwise 24 zeros,
a one, then `u` in 16 bits. Each stream is zero-padded to a byte. Decoders reject
streams whose length is not exactly what the codes use.

**Canonical encoder** (required for byte-identical conformance; any weights
decode). Per plane, over rows `y = min(8, th-1), +16, ...` and `x = 1..X`, `X` the
largest multiple of 8 not above `tw-1`, accumulate exactly `M[i][j] = sum(tap[i] *
tap[j])` and `t[i] = sum(tap[i] * d)`, where `d = sample - U` is reduced like a tap.
In binary64 without fused operations add 16 to the diagonal, solve `M w = t` by
elimination without pivoting in index order, and store
`min(max(floor(64*w + 0.5), -128), 127)`. Use weights `16,16,16,0,...` when
`X = 0`, `th < 2`, or a pivot is below 1. Use stored mode when the coded tile is
not smaller, or when the unused cell of `cfa = 4` is not zero.

### 3.11 CRAW Live VL — Visually Lossless (codec id 6)

A **lossy** real-time mode. Samples are rounded to a step that follows the
measured sensor noise, then coded losslessly with causal Rice codes. Samples
stay linear: there is no tone curve, transform, colour mixing or synthetic
noise. Without a step table, or where every step is 1, it is lossless.

Uses the header, flags and tile geometry of §3.1 with `codec_id = 6`, except:

- `frame_crc` covers the samples the **decoder outputs**, not the source;
- a step table sits between the 24-byte header and `tile_offset`:

```
u16  step_count              0..63
u16  white                   clipping level, < 2^bit_depth; 0 = 2^bit_depth - 1
step_count times:
    u16 level                strictly increasing, < 2^bit_depth
    u16 step                 1..4095
```

`knot(v)` is the number of entries with `level <= v`. Knot 0 has step 1; knot
`i` has the step of entry `i`. `white` only guides encoders. All CFA codes,
including 4 (§3.8), are allowed. Each cell position is an independent plane in
the order `(0,0),(0,1),(1,0),(1,1)`. A tile is:

```
u8 mode = 0                  coded
u32 len[3]                   bytes in the streams of planes 0, 1 and 2
u8[] streams                 planes 0..3; plane 3 runs to the end of the tile

u8 mode = 1                  stored: as §3.6, the exact source samples
```

Each stream is an MSB-first bit string, zero-padded to a byte. Visit rows, then
blocks of 16 samples (the last has `n = min(16, tw-x0)`), inside the tile only.
`r` denotes reconstructed samples. For each block:

1. **Step.** In row 0 the knot is 0 and nothing is written. Otherwise
   `c = knot(sum(r[y-1][x] over the block) / n)`. If the step of `c` is 1, use
   `c`. If not, read one bit: 0 uses `c`; 1 is followed by a 6-bit knot, which
   must be `<= step_count`. `S` is the chosen knot's step.
2. **Rice parameter.** `s` as in §3.4, from the block sums defined in step 4;
   then `s = s / S`, `v = (s * 11) >> 4`, `k = min(bit_length((v >> 5) + 1) - 1, 16)`.
3. **Samples.** Read `u` with the code words of §3.4, undo the zigzag to get
   `e`. `pred` is the predictor of §3.7 applied to `r`. Then
   `r[y][x] = (floor((pred + floor(S/2)) / S) + e) * S`.
4. **Block sum** for later blocks: `S(y,bx) = sum(u) * S * 16 / n`.

Divisions truncate. Decoders reject malformed tables, knots out of range,
samples outside the bit depth, overrun streams and unknown tile modes.

**Canonical encoder** (required for byte-identical conformance; any legal
choice decodes). With `lo`, `hi` the block's smallest and largest source sample
and `C` the step of `c`:

- `C = 1`: use `c`;
- else `hi + floor(C/2) >= white`: use knot 0, so clipped areas stay exact;
- else `2*C > 3*step(knot(lo)) + 1`: use `knot(lo)`, which protects dark detail
  beside bright areas;
- else use `c`.

A source sample `v` becomes `floor((v + half) / S) * S` with `half = floor(S/2)`.
For even `S`, subtract 1 from `half` when `(left ^ up) & 1`, where `left` (0 in
column 0) and `up` are the neighbouring **source** samples of the plane. Ties
then fall both ways and the average brightness does not shift. Use stored mode
when the coded tile would not be smaller.

**Building the table (non-normative).** Noise variance at code `x` is modelled
as `read_var + gain * max(0, x - black)`, the model of §2.1, which writers
store in the frame's `noise_model`. The reference tools use
`step = floor(quality * sigma + 0.5)`, at least 1, and add an entry when the
step has grown by at least 1/16. Quality 1 keeps the error of each sample near
or below one sigma, about 0.3 sigma RMS at most. The model must come from measurement: platform
noise profiles were found to overstate sigma 3-5 times at low ISO on one phone.
An overstated model costs real detail, so when a learned model and a per-frame
estimate disagree use the lower, and when neither is reliable write no table.
A model with `source: "platform"` alone is not reliable in this sense.

---

## 4. LSHD

```
i64 timestamp_ns, u32 id, u16 map_w, u16 map_h,
f32[4 * map_w * map_h]   gains, 4 per grid point, colour order R, Gr, Gb, B
                         (Gr = green in red rows); row-major points over the
                         encoded (post-crop) frame, points at cell centres
```
Writers emit a new LSHD chunk only when the map changes; each frame refers to
the map in force with `"lshd_ref": id` in its per-frame JSON. Ids are unique
within a file. A frame without `lshd_ref` has no lens-shading information.

## 5. AUDI

```
i64 timestamp_ns of first sample
u8  format  1 = PCM S16, 2 = PCM F32, 3 = PCM S24 (packed 3 bytes)
u8  channels
u16 reserved
u32 sample_rate
u32 frame_count
u8[] interleaved samples
```
F32 can represent values outside the normalized range without integer storage
clipping; it does not prevent microphone/ADC or upstream processing clipping.
The format also supports S16/S24. Recorders commonly capture S16; readers
must follow each AUDI chunk's format field rather than assume F32 capture.

## 6. IMU_

```
u8 sensor   1 = gyroscope (rad/s), 2 = accelerometer (m/s^2)
u8[3] reserved
u32 count
{ i64 timestamp_ns; f32 x, y, z; } [count]   Android sensor coordinates
```
Timestamps share the frame clock (`timestamp_source`). Gyroscope and
accelerometer use the same raw Android sensor axes; META records
`"imuAxes": "android"`, `sensorOrientation` and `lensFacing` (`back` /
`front`) so readers can map them to the image. Frame JSON may carry
`rollingShutterSkew` (ns, first to last row).

Compatibility: early takes without `imuAxes` but with
`"gyroMapperVersion": 1` stored gyroscope samples rotated into a camera
frame M = Rz(90 deg - sensorOrientation) * [[0,1,0],[1,0,0],[0,0,-1]] (x
negated for front cameras); readers recover Android axes with M transposed.

## 7. INDX

```
u32 count
{ u8[4] fourcc; u32 reserved; u64 offset; i64 timestamp_ns; } [count]
```
Lists every chunk except META and INDX, in file order.

---

## 8. Roadmap (non-normative)

- Future codec id (unassigned): interleaved rANS with context modelling
- run mode for flat / black tiles
- BWF timecode export


### Composed DCG/DSG RAW and recording bit depth

The frame payload's `bit_depth` describes the stored sample codes, not the ADC
precision or measured dynamic range. A verified DCG/DSG RAW14 stream must be
encoded with `bit_depth: 14` when its samples use that range, even if the camera's
stock static metadata describes a different, 10-bit mode. Do not truncate,
right-shift, or mask the original values to fit that stale metadata.

Black/white levels describe calibration in the stored code domain. They do not
select the codec bit depth. For example, a RAW14 payload can have an optical
black near 1024 and a per-frame white level of 15424; neither implies a different
payload depth. Preserve valid `dynamic_black_level` / `dynamic_white_level`
(or the existing flat `dynamicBlackLevel` / `dynamicWhiteLevel` fields) per frame.
A container white level cannot establish the information-bearing sensor precision.

The `dcg14_gbrg_codec1` through `dcg14_gbrg_codec4` golden vectors cover
codecs 1-4 with values above 1023 and nonzero low bits. They are synthetic codec
conformance fixtures, not evidence of any camera's ADC precision.
