# Codec 5: CRAW Dense — 2026-12-10

This report documents the codec 5 experiment and its validation as of 2026-12-10. It compares payload size and isolated encoding/decoding cost on 16 frames from one phone. Ten frames were held out from tuning, but the corpus contains no real high-ISO footage.

The headline size result is therefore evidence on this corpus, not proof that Dense beats JPEG XL or other codecs across cameras, ISO ranges or scenes. The speed tests run from memory and do not establish sustained camera recording. Keep these limits attached when quoting the tables.


**10.9 % smaller than Compact, 21.9 % smaller than Live and 5.7 % smaller than
JPEG XL effort 3 on 16 real frames, at about the encode cost of codec 1.** It is
the first CRAW codec to pass the roadmap's JPEG XL size gate: smaller than
effort 2 and 3 on all 16 frames (and than effort 7 on 14 of 16).

## Corpus

The first frame of 16 different takes from one phone (Xiaomi 25080RABDG,
MT6878): fifteen 10-bit and one 14-bit, 4080x3060 or 4080x2040, ISO 50-52.
**There is no real high-ISO footage in it**; two frames with added synthetic
Poisson-Gaussian noise stand in. Design choices were tuned on six of the frames;
the other ten were only measured. Footage is not included.

## Size (payload bits per sensor sample, pixel-weighted)

| corpus | 1 | 2 | 3 Live | 4 Compact | **5 Dense** | JXL e2 | JXL e3 | JXL e7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all 16 | 4.266 | 4.457 | 4.333 | 3.799 | **3.384** | 3.739 | 3.588 | 3.530 |
| tuned on (6) | 4.615 | 4.863 | 4.691 | 4.157 | **3.736** | 4.105 | 3.947 | 3.907 |
| held out (10) | 4.073 | 4.232 | 4.136 | 3.601 | **3.190** | 3.538 | 3.389 | 3.323 |
| synthetic noise (2) | 6.829 | 6.782 | 6.510 | 6.105 | **5.976** | 6.135 | 6.062 | 6.114 |

JPEG XL is `cjxl -d 0` on the four CFA planes stacked as one gray image, its
best layout in the 2026-10-30 comparison. The gain shrinks as noise grows: noise
cannot be predicted. On the synthetic frames Dense saves only 2.1 % over Compact.

## Speed

One thread on one MT6878 big core (CPU time, minimum of repeated runs), mean of
the 16 frames, frame CRC off:

| codec | encode ms | decode ms |
|---|---:|---:|
| 1 Balanced | 42.6 | 133.2 |
| 3 Live | 23.1 | 30.1 |
| 4 Compact | 152.3 | 82.0 |
| **5 Dense** | **47.4** | **62.0** |

Apple M1, same method, other jobs running: Dense 21.7 / 41.0 ms, Balanced
23.3 / 59.6, Compact 83.2 / 63.9, Live 8.6 / 18.6.

Three encoder workers, one frame each (a recorder's arrangement), same 12.5 MP
10-bit frame in memory, on the phone:

| codec | s | fps overall | fps last 10 s | MB/s at 30 fps |
|---|---:|---:|---:|---:|
| 3 Live | 45 | 97.4 | 103.3 | 208 |
| 1 Balanced | 45 | 58.0 | 62.8 | 207 |
| **5 Dense** | 120 | 54.2 | 53.6 | **163** |

This is codec throughput from RAM. Camera, preview, audio, storage and recorder
queues were not running, so it does not prove sustained capture. Dense needs
roughly twice Live's CPU; whether that fits beside the rest of a camera app, and what
it does to battery and heat, needs a recorder test.

## Where the gain comes from

Modelled on six frames before any codec code was written (`model.cpp` is the
later exact-integer version, used for tuning):

- Least-squares weights per tile instead of a fixed predictor: about 3-4 %.
- Reading the other colour planes, above all the greens on every side of an R or
  B sample: about 6-7 %, the largest single step.
- Taking each sample's Rice parameter from finished neighbouring residuals
  instead of storing one per 16 samples.

Tried and left out: B predicted from R (0.03 %), two more green gradients
(0.2 %), tiles of 64 (worse) or 256 (no gain), and Huffman tables per context
(about 1.5 % smaller, but with tables to store or standardise and a larger cache
footprint). The last is the most promising next step.

## Validation

- 17 new golden vectors; Python reference, C++ encoder and C++ decoder agree byte
  for byte. All earlier vectors are unchanged.
- 4,000 random frames (every bit depth and CFA, odd tiles, 1-sample planes) round
  trip, and the NEON and plain C++ (x86-64) encoders produce identical bytes.
  This test found and fixed an index wrap that broke the non-NEON build.
- About 12,000 corrupted payloads under AddressSanitizer/UBSan: no findings.
- A real 30-frame burst recompressed with `craw_compact --codec 5`; every frame verified.

Not done: app integration, real high-ISO footage, other cameras, the pinned
`bench/comparison` harness (its CMake file lists the new sources, but it was not
rebuilt and still runs codecs 1-4 only).
