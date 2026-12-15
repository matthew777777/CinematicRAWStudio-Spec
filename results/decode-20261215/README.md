# Decoding speed of codecs 3 and 5 — 2026-12-15

This report measures how long the reference decoder takes to rebuild one frame
from a codec 3 (Live) or codec 5 (Dense) payload, before and after the decoder
change of 2026-12-15 (Decoder commit `b68b7f3`). The output is identical, bit
for bit; only the time changes. The frames were decoded from memory, so these
are codec timings. They are not playback frame rates in the app.

**At 4 threads a 12.5 MP 10-bit frame now decodes in about 5.6 ms (codec 3) and
16.5 ms (codec 5)**, down from about 9.5–14 ms and 20–22 ms. Both are now inside
a 20 ms per-frame budget. 50 MP 16-bit frames are not: Dense still needs about
71 ms.

## Corpus and method

- Eight frames: the first and the middle frame of four takes from one phone
  (Xiaomi 25080RABDG, MT6878): two 4080x2040 and two 4080x3060 10-bit, two
  8192x6144 and two 4096x3072 16-bit. Footage is not included.
- Each frame was decoded from its take and re-encoded as codec 3 and codec 5
  (tile 128, frame CRC off, PFOR off) by `prep.cpp`, the reference encoder.
- `decbench.cpp` decodes each payload repeatedly and keeps the fastest wall
  time. Every result was compared with a hash of the original samples; all
  matched.
- Phone: arm64 build (NDK 27, `-O3 -march=armv8-a+crc`), unpinned. 1 thread
  and 4 threads. The before build is Decoder `42970f4`.
- Phone timings drift by about ±10 % with temperature. Comparisons between
  builds (`ab.sh`) alternated the builds and kept each one's best round.
  Single runs in `phone-decode.txt` are more noisy than that.

## Results (ms per frame, fastest of 5)

| frame | codec | 1 thread before → after | 4 threads before → after |
|---|---:|---:|---:|
| 4080x2040 10-bit | 3 | 22.8 → 15.9 | 10.0 → 3.8 |
| 4080x3060 10-bit | 3 | 34.2 → 23.6 | 9.5–14.2 → 5.6 |
| 4096x3072 16-bit | 3 | 31.3 → 23.5 | 13.2–14.8 → 5.8–6.2 |
| 8192x6144 16-bit | 3 | 125.8 → 95.1 | 38.1–39.9 → 22.7 |
| 4080x2040 10-bit | 5 | 43.9 → 41.9 | 14.4–17.1 → 11.0 |
| 4080x3060 10-bit | 5 | 66.0 → 63.1 | 20.3–22.3 → 16.5 |
| 4096x3072 16-bit | 5 | 82.2 → 66.7 | 23.7–29.9 → 17.6 |
| 8192x6144 16-bit | 5 | 325.4 → 264.9 | 87.4–94.6 → 70.9–71.7 |

Frames with a frame CRC, as written by the app's Convert to CRAW Dense, have
to be checksummed after decoding. For the two 4080x3060 frames at 4 threads
that takes codec 3 to about 7.5 ms (before: 11.7–14.0) and codec 5 to about
18.5 ms (before: 20.2–21.2).

## Where the time went

- **All codecs, 4 threads:** starting and joining four threads cost 1.8 ms per
  frame on average on this phone. Decode workers now stay alive between
  frames. This is most of the 4-thread gain.
- **Codec 3:** tiles were decoded through a 256 KB integer buffer and then
  copied. Rows now go straight into the frame. Blocks unpack with NEON table
  lookups.
- **Codec 5:** the compiler did not inline the four-code Rice decoder, so it
  made a call for every four codes and kept the bit positions in memory. 16-bit
  prediction ran its four colour chains one after another; they now overlap.
  At one thread, entropy decoding (~31 ms of 63) and prediction (~25 ms) are
  now close to their instruction limits on this core.
- **Frame CRC:** it is now computed in one band per thread and combined.
  Most of the remaining ~2 ms is re-reading the frame from memory.

Tried and left out: folding the taps in Dense prediction into the weight of the
sample above (slower on this core) and writing output rows during prediction
(it saved 4 ms of copying but slowed prediction by as much).
