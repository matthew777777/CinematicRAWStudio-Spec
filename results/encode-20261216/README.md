# Encoding speed of codecs 3 and 5 — 2026-12-16

This report measures how long the reference encoder takes to code one frame as
codec 3 (Live) or codec 5 (Dense), before and after the encoder change of
2026-12-16 (Encoder commit `cfed0e5`). The output is identical, byte for byte;
only the time changes. Frames are encoded from memory, so these are codec
timings, not a full recorder with preview, sound and storage.

**At 4 threads a 12.5 MP 10-bit frame now encodes as Live in about 6.9 ms
(1805 MP/s, down from 9.9 ms: +43 %) and as Dense in about 12.7 ms (984 MP/s,
down from 15.1 ms: +19 %). 16-bit Live is 2.5–2.6× faster at any thread count.**

## Corpus and method

- The 16 payloads of the [2026-12-15 decoding report](../decode-20261215/README.md):
  eight frames from four takes from one phone (Xiaomi 25080RABDG, MT6878), two
  4080x2040 and two 4080x3060 10-bit, two 8192x6144 and two 4096x3072 16-bit,
  each as codec 3 and codec 5 (tile 128, frame CRC off, PFOR off). Footage is
  not included.
- `encbench.cpp` decodes each payload to RAW, encodes it repeatedly and keeps
  the fastest wall time. **Every encode is compared with the stored payload;
  all 16 match byte for byte** before and after.
- Phone: arm64 build (NDK 27, `-O3 -march=armv8-a+crc`, `build.sh`), unpinned,
  1 and 4 threads. The before build is Encoder `a353170`.
- Builds were compared with `ab.sh`: the builds alternate, four rounds, and
  each keeps its best per-codec mean. This cancels most of the ±10 % thermal
  drift. `phone-encode.txt` has single per-frame runs of both builds.

## Results (mean ms per frame, best of 4 alternating rounds)

| frames | codec | 1 thread before → after | 4 threads before → after |
|---|---:|---:|---:|
| 10-bit (4) | 3 Live | 19.2 → 19.0 | **9.0 → 6.3** (1158 → 1655 MP/s) |
| 10-bit (4) | 5 Dense | 33.6 → 34.5 | **14.1 → 12.4** (738 → 840 MP/s) |
| 16-bit (4) | 3 Live | **200.5 → 78.3** (157 → 402 MP/s) | **53.6 → 21.3** (587 → 1475 MP/s) |
| 16-bit (4) | 5 Dense | 117.4 → 116.5 | **38.0 → 33.8** (827 → 931 MP/s) |

The 12.5 MP frames alone (4080x3060, two frames, five alternating rounds, 4 threads):
Live 9.89 → 6.92 ms (1263 → 1805 MP/s), Dense 15.05 → 12.68 ms (829 → 984 MP/s).

One-thread differences under 3 % are within the noise.

## What changed

- **All codecs, 2+ threads:** a frame used to start and join its threads.
  Workers now stay alive between frames, as in the decoder; a frame that finds
  them busy (a recorder encoding from several threads) starts its own as
  before. Most of the 10-bit and Dense gain.
- **Codec 3, 16-bit samples:** this path predicted, measured and packed one
  sample at a time. It now predicts with the 10-bit path's deinterleaving NEON
  loads (residuals in 32-bit lanes), finds block widths and PFOR exception
  counts with NEON, and packs any block of width ≤ 16, nearly all of them,
  through the NEON packer, which writes the same bits.

## What it means for recording

A recorder that encodes with several single-threaded workers (the arrangement
of `pace.cpp` in the [2026-12-10 report](../auto-20261210/README.md)) gets no
10-bit gain: one-thread speed did not change. `pace2.cpp` (`pace.cpp` reading a
real 4080x3060 frame) confirms it. Both builds encode about 24 ms (Live) and 44 ms
(Dense) per frame there. With the new encoder that recording dropped no
frame up to 93 fps of Live and 65 fps of Dense in the better of two runs, and
up to 80 and 43 fps in the other (`phone-pace-ab.txt`; the old encoder reached
up to 120 fps of Live in one of its runs, so the spread between runs is large). The gains apply to multi-threaded encoding (one
frame at a time, conversion, export) and to every 16-bit Live recording.

CRAW Auto's own measurement rose with the new build (Live about 1670, Dense
about 900 MP/s) although the per-frame times in the same recording simulation
did not. This is not yet explained. Dense's real capacity there, three
workers at about 44 ms per 12.5 MP frame, is about 850 MP/s, and CRAW Auto
plans with at most 80 % of what it measures.
