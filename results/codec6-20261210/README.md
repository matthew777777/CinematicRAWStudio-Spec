# Codec 6 (CRAW Live VL), 2026-12-10

This report measures **lossy** CRAW Live VL against lossless modes on footage from one MT6878 phone. The reported size reductions are not lossless compression gains: codec 6 rounds samples using a noise estimate, so the original sensor values cannot be reconstructed exactly.

The tables report payload sizes and measured sample error, followed by isolated phone timings. The final section lists what was not tested. In particular, these results do not establish perceptual transparency, compatibility across other sensors, or sustained camera recording with the rest of the app running.


Footage from one phone (MT6878, 10-bit GBRG). Payload sizes only. Codec 6 is
**lossy**; codecs 1 and 3 are lossless. Noise models are the calibrated ones,
gain = 2.5e-4 x ISO.

## Size and error (bits per pixel, host)

| take | codec 3 | codec 1 | codec 6, no table (lossless) | codec 6, quality 1 | vs codec 3 | RMS error | quality 1.5 | vs codec 3 | RMS error |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ISO 50 video 4080x2040 | 3.374 | 3.151 | 2.735 | 2.728 | -19% | 0.04 s | 2.693 | -20% | 0.13 s |
| ISO 50 burst A 4080x3060 | 4.177 | 4.239 | 3.578 | 3.435 | -18% | 0.18 s | 3.104 | -26% | 0.39 s |
| ISO 50 burst B | 4.433 | 4.418 | 3.891 | 3.786 | -15% | 0.14 s | 3.480 | -22% | 0.38 s |
| ISO 119 | 5.200 | 5.301 | 4.715 | 3.938 | -24% | 0.25 s | 3.376 | -35% | 0.46 s |
| ISO 4653 | 5.562 | 5.790 | 4.990 | 2.956 | -47% | 0.27 s | 2.290 | -59% | 0.40 s |

`s` is the noise sigma at each sample. Mean brightness shift was at most
0.003 s. Clipped samples stay exact.

## Phone speed (4080x3060, isolated codec, short runs)

| | codec 3 | codec 1 | codec 6, quality 1 |
|---|---:|---:|---:|
| encode, 6 workers, ISO 50 frame | 114-145 fps | 51-67 fps | 62-73 fps |
| encode, 6 workers, ISO 4653 frame | 113-119 fps | 54-63 fps | 48-58 fps |
| decode, ISO 4653, mean per frame | 16.8 ms | 41.9 ms | 29.1 ms |

Six back-to-back 550-frame loops (about 50 s, ISO 4653) ran at 57-68 fps with
no downward trend.

## Not established

- Camera capture with preview, sound and storage running.
- Viewer tests: "visually lossless" here rests on the error being below the
  noise, not on a panel of viewers.
- Other sensors, 14-bit DCG noise, and ISO 120-4600. The blind estimator
  declined the one DCG frame tried, which is then stored losslessly.
