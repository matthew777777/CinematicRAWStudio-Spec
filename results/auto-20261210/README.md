# Codec ranking and CRAW Auto — 2026-12-10

This dated report measures six codec modes on a small set of frames from one MT6878 phone, then checks whether isolated codec-speed measurements predict a simple queued recording workload. It is evidence for that device and test setup only—not a guarantee of camera capture performance.

The report separates payload size, isolated codec throughput and a short queue simulation. In particular, the queue test is not a full Camera2 recorder test with preview, audio, storage and thermal soak. Read the limitations before using these figures to select a production recording mode.


## All six codecs on the same frames

One thread on one MT6878 big core (Xiaomi 25080RABDG), CPU time, minimum of
repeated runs, frame CRC off. Five real 10-bit frames: two 4080x2040 daylight,
three 4080x3060 (indoor, ISO 119, ISO 4653). Speed in megapixels (million sensor
samples) per second, which does not depend on the frame rate.

| codec | bits per sample | encode MP/s | decode MP/s | status |
|---|---:|---:|---:|---|
| 2 Live v1 | 5.226 | 568 | 369 | deprecated |
| **3 Live** | 5.078 | 493 | 377 | fastest offered |
| 1 Balanced | 5.069 | 278 | 86 | deprecated |
| **5 Dense** | **4.197** | 245 | 185 | smallest lossless |
| **6 Live VL** (lossy) | 3.591 | 231 | 124 | lossy |
| 4 Compact | 4.559 | 73 | 136 | deprecated |

- Dense beats Compact on size, encode and decode speed.
- Balanced saves 0.2 % over Live for 1.8 times the encode and 4.4 times the decode time.
- Live v1 encodes 15 % faster than Live, with files 3 % larger overall and up to
  6.5 % larger per frame. It was smaller (1 %) on the two daylight frames.

Codec 6 used each frame's own noise estimate at quality 1. Dense needed 4.0 to
4.1 ms per megapixel on every frame, Live 1.9 to 2.1: the cost hardly depends on
size, light or ISO, so one measurement can predict other recordings.

## Does the measurement predict a recording?

`pace.cpp`: three encode workers, a queue of six frames that drops when full, and
a source at a fixed rate for 6 s (a recorder's arrangement), 4080x3060, same phone,
raised thread priority. `craw::measureCodecSpeeds(3)` ran first.

| codec | measured | frame time predicted / real (no drops) | no drops up to | first drops at |
|---|---:|---:|---:|---:|
| 3 Live | 1426 MP/s | 26.3 / 23.8-24.9 ms | 90 % (102.8 fps) | 100 % (114.3 fps) |
| 5 Dense | 691 MP/s | 54.2 / 49.9-57.8 ms | 70 % (38.7 fps) | 80 % (44.2 fps) |

Eight repeated measurements gave 1172-1718 MP/s for Live and 641-749 for Dense. An
earlier version without a warm-up gave 234-746 for Dense, because new threads start
on slow cores; the shipped one warms up for 0.45 s.

CRAW Auto uses at most 80 % of the measured speed. That selects Dense for 12.5 MP at
30 fps (375 MP/s) and Live at 60 fps (749 MP/s), also with the lower speeds measured
while the camera runs (Live 1118, Dense 507 MP/s).

The numbers above predate the faster Dense encoder of the same day, which writes the
same bytes with 20-25 % fewer CPU cycles (Apple M1, four real frames, 10 and 14 bit).

Limits: one phone, short runs from memory. Camera, preview, audio, storage and long
heating were not running, so a recorder should also watch its queue and switch to
Live when it fills. Footage is not included.
