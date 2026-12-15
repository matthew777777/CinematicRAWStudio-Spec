# Compression and performance evidence

This page is the evidence index for CRAW's six assigned frame-codec IDs. It is for readers comparing compression, CPU cost and recording suitability—not a promise of performance on every camera or computer.

**Quick reading:** IDs 1–5 reconstruct the stored RAW samples exactly. ID 6 (Live VL) is lossy. IDs 1, 2 and 4 are deprecated; for new recordings, consider 3 (Live), 5 (Dense, lossless) or 6 (Live VL, lossy) according to the required fidelity and measured workload. Codec names are labels; the numeric ID defines the on-disk format.

Start with the registry below, then use the linked dated reports for the actual test inputs and measurements. The reports are deliberately kept separate: different dates, devices and corpora are not one comparable benchmark.


CRAW is an independent-frame RAW container and codec family. Codecs 1-5 are
lossless; codec 6 is lossy, with error kept below the sensor noise. Its
compression advantage over other formats must be measured on identical samples;
it is not implied by the format name, prediction method or entropy coder.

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
