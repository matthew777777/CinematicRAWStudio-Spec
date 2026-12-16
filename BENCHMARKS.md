# Benchmarks: smaller files, real-time speed, all measured

CRAW is built to be measured, not just claimed. Every figure on this page links to a dated report with its inputs, revisions and raw timings, so you can check it or reproduce it yourself.

## Headline results

| | Result | Source |
|---|---|---|
| **Beats JPEG XL, losslessly** | CRAW Dense is **5.7 % smaller than JPEG XL effort 3** and smaller than efforts 2 and 3 on **16 of 16 real frames** (and than effort 7 on 14 of 16). It's also 21.9 % smaller than Live and 10.9 % smaller than Compact. | [Dense, 2026-12-10](results/dense-20261210/README.md) |
| **Recording headroom on a phone** | CRAW Live encodes at **1426 MP/s** and recorded 12.5 MP frames at **103 fps without a single drop**. Dense records lossless at **691 MP/s**, up to 39 fps of 12.5 MP frames without drops. | [CRAW Auto, 2026-12-10](results/auto-20261210/README.md) |
| **Decodes inside a 20 ms frame** | A 12.5 MP 10-bit frame decodes in **5.6 ms (Live)** and **16.5 ms (Dense)** on 4 phone threads. That's **1.7–2.5× faster** for Live than before the 2026-12-15 decoder. | [Decoding, 2026-12-15](results/decode-20261215/README.md) |
| **Real-time encoding** | On 4 phone threads a 12.5 MP 10-bit frame encodes as Live in **6.9 ms (1805 MP/s, +43 %)**, and as lossless Dense in **12.7 ms (+19 %)**, faster than Dense decodes. 16-bit Live is **2.5× faster** at any thread count. Every file is byte-identical to before. | [Encoding, 2026-12-16](results/encode-20261216/README.md) |
| **Smaller still, when lossy is fine** | Live VL keeps error below the sensor's own noise and saves **15–59 %** over lossless, with the most at high ISO, where noise costs the most bits. | [Live VL, 2026-12-10](results/codec6-20261210/README.md) |
| **Picks the right codec for you** | CRAW Auto measures the device and chooses: lossless Dense for 12.5 MP at 30 fps, and Live at 60 fps, using at most 80 % of the measured speed. | [CRAW Auto, 2026-12-10](results/auto-20261210/README.md) |

**Choosing a codec:** IDs 1–5 reconstruct the stored RAW samples bit for bit. Record with **3 (Live)** for speed, **5 (Dense)** for the smallest lossless files, or **6 (Live VL)** for the smallest visually lossless files. IDs 1, 2 and 4 are kept for reading older takes. Codec names are labels; the numeric ID defines the on-disk format.

**How to read the numbers:** each report covers specific devices and footage (mostly one phone, mostly low ISO), and codec timings run from memory. So treat them as strong, reproducible evidence on that material, not as a guarantee for every camera or for a whole recording pipeline. Different dates, devices and corpora are kept in separate reports on purpose.

## Implemented codec registry

| ID | Display name (historical alias) | Method | Intended use |
|---:|---|---|---|
| 1 | CRAW Balanced — Legacy (CRAW-Fast) | colour differences, MED, causal block-adaptive Rice | deprecated; no smaller than Live, slower both ways |
| 2 | CRAW Live v1 — Legacy (CRAW-Live) | left prediction, adaptive fixed-width blocks | deprecated; larger than Live |
| 3 | CRAW Live (CRAW-Live v2) | four-neighbour prediction, adaptive fixed-width blocks, optional patches | live recording |
| 4 | CRAW Compact — Legacy (CRAW-Compact) | per-tile predictor search, explicit block Rice parameters | deprecated; larger and slower than Dense |
| 5 | CRAW Dense | per-tile least-squares prediction across colour planes, contextual Rice, four bit streams | smallest lossless files; about codec 1's encode cost |
| 6 | CRAW Live VL — Visually Lossless | rounding to a step below the measured noise, four-neighbour prediction, causal block-adaptive Rice | smaller live recordings; lossy; needs a measured noise model |

Display labels do not change IDs, payloads or legacy metadata names. Historical
benchmark reports retain their labels. “Fast” predates Live and
does not mean fastest among these modes. No ID is reserved for a future rANS
codec. Codec 3 patched-block search is off in the comparison and in the default
live encoder. Codec 1's Rice parameter adapts from neighbouring blocks; it has
no implemented rANS coder or temporal prediction.

## Ranking and CRAW Auto

[2026-12-10 results](results/auto-20261210/README.md): all six codecs in megapixels
per second, why 1, 2 and 4 are deprecated, and how well the CRAW Auto measurement
predicts a recording.

## Reproducible comparison

See [bench/comparison/README.md](bench/comparison/README.md) for the complete
driver, native benchmark, pinned dependency instructions, Android build and
standalone device batch. Test all four lossless CRAW modes and JPEG XL lossless efforts
1–3 on the same uint16 samples. JPEG XL is tested both on the Bayer mosaic and
on reversibly stacked CFA planes. Neither representation demosaics or scales.

Current run: [2026-10-30 results](results/comparison-20261030/README.md).
Retain source take and extracted RAW SHA-256 hashes, revisions, executable
hashes, all timing observations, CPU time, process peak RSS and round-trip
checks. Source footage is an external input and is not redistributed here.

Size comparisons are image-payload comparisons: they exclude CRAW audio,
metadata, chunk checksums/indexes and a possible JPEG XL video container.
JPEG XL files include their own image headers. Encoding uses actual source bit
depth with no normalization. A size gate only passes on the tested corpus;
results from two correlated takes cannot establish universal superiority.

Codec 5: [2026-12-10 results](results/dense-20261210/README.md): smaller than JPEG XL
effort 3 on 16 of 16 frames from one phone, all near ISO 50.

Decoding speed: [2026-12-15 results](results/decode-20261215/README.md): codecs 3
and 5 on one phone, before and after the 2026-12-15 decoder change.

Encoding speed: [2026-12-16 results](results/encode-20261216/README.md): codecs 3
and 5 on one phone, before and after the 2026-12-16 encoder change.

Codec 6: [2026-12-10 results](results/codec6-20261210/README.md). Never list its
sizes beside lossless ones without saying that it is lossy.

## Interpreting measurements

- Host codec timing is not phone timing or capture fps. Record the actual
  codec ID: the 2026-10-27 host report's “Live” means codec 2, not codec 3.
- Report encode and decode separately. Compact's 2026-10-28 eight-frame result
  saved 9.57% versus Live v2 but cost 10.44× encode and 3.79× decode time on
  that host. It did not meet the live-performance goal.
- Peak RSS is a process high-water mark, not incremental workspace. The
  comparison uses separate encode/decode processes and includes allocation
  and, for plane JPEG XL, rearrangement in codec timing.
- Sustained in-memory phone loops measure the isolated codec under that
  device's scheduler/thermal conditions. They do not establish sustained
  Camera2 acquisition, recorder queue health, preview, sound or storage.
- End-to-end acceptance must separately record actual frame timestamps,
  frame gaps, acquisition/queue/commit losses, memory, thermal state, sound,
  finalization and playback. No frame duplication may
  be used to inflate capture throughput.

## Historical evidence and open gates

The README/roadmap's 650–700 MPix/s and 52–56 fps figures are historical
throughput reports for one device and configuration. The checked-in early
device JSONs represent different, slower revisions and a synthetic 10-bit
corpus. They do not independently reproduce those later claims. No sustained
recording guarantee follows from either set of numbers.

The existing golden vectors, independent reference, corruption checks, WAV
tests and compaction tests support functional correctness. They do not settle
relative compression, security, device compatibility or editor interoperability.
Actual Resolve import and a sustained full recorder run need their own dated
results. rANS, richer context models and temporal coding remain future research;
first publish reproducible evidence for the implemented modes.
