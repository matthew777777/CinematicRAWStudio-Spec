# Cinematic RAW Studio

**An open RAW video format, with the tools to shoot, check, grade and deliver it.**

Cinematic RAW Studio puts everything a shot needs into a single `.craw` file: sensor frames, capture metadata, audio, motion samples, lens calibration, lens-shading maps and preview images. No folders of thousands of DNGs, no lost sound files. The format is open, documented and backed by a reference implementation with shared test vectors, so your footage never depends on one vendor's app.

Around the format there is a complete toolchain:

- **Desktop tools** inspect and verify a take, export CinemaDNG + WAV, mount it as a virtual folder for your editor, or render graded video. They run on macOS, Linux and Windows and are set up with a single installer.
- **A terminal editor** browses, develops and renders takes right in your shell.
- **An Android app** grades with the full RapidRAW engine on the phone's GPU, edits with sound and delivers MP4, 10-bit HDR (HLG), stills or CinemaDNG.

**New to the project?** Start with [Getting started](GETTING_STARTED.md). It covers installation and the first workflows on macOS, Linux and Windows.

## What is in this project?

The format and tools are split across five repositories:

| Repository | What it provides |
|---|---|
| [Spec](https://github.com/matthew777777/CinematicRAWStudio-Spec) (this repository) | The file-format specification, reference implementation, test vectors, benchmark methodology and desktop installer. |
| [Encoder](https://github.com/matthew777777/CinematicRAWStudio-Encoder) | A C++20 library and command-line tools for writing CRAW recordings. |
| [Decoder](https://github.com/matthew777777/CinematicRAWStudio-Decoder) | A C++20 reader, integrity checker, CinemaDNG/WAV exporter and virtual filesystem mount. |
| [TUI](https://github.com/matthew777777/CinematicRAWStudio-TUI) | A terminal-based browser, RAW developer and video renderer. |
| [Android](https://github.com/matthew777777/CinematicRAWStudio-Android) | A phone app for viewing, grading and editing CRAW footage. |

The repositories are developed separately. The desktop installer checks out and builds the desktop components together.

## Install the desktop tools

Choose your operating system.

**macOS or Linux — Terminal**

```sh
curl -fsSL https://raw.githubusercontent.com/matthew777777/CinematicRAWStudio-Spec/main/scripts/install.sh | bash
```

**Windows 10/11 x64 — PowerShell**

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/matthew777777/CinematicRAWStudio-Spec/main/scripts/install.ps1)))
```

Open a new terminal when installation finishes. The installer builds the Encoder, Decoder and TUI and installs the `craw` command and related tools. It does not run the test suites.

See [Getting started](GETTING_STARTED.md) for platform prerequisites, Resolve setup, phone transfer and troubleshooting. See [installer details](scripts/INSTALLATION.md) before changing or scripting the installation.

## Common tasks

```sh
craw                         # open the browser and editor
craw info "take.craw"        # inspect recording metadata
craw verify "take.craw"      # check container integrity
craw mount "take.craw"       # mount as a CinemaDNG sequence
craw unmount                 # close mounted takes
craw export "take.craw"      # write CinemaDNG frames and WAV
craw pull --mount            # copy the newest phone take and mount it
```

For rendered video, use the editor or the TUI export command:

```sh
craw-tui export -f "take.craw" -F prores422hq -o "exports"
```

The available export formats depend on the FFmpeg build installed on the computer. Run `craw-tui profiles` to see the formats available on that system.

## The CRAW file

CRAW is a chunked container. It stores frame payloads alongside the information needed to interpret them. Audio and motion data use the same recording time base as the video; calibration and lens data travel with the take rather than depending on a camera database.

The format is currently **draft version 0.2**. It is not yet frozen as version 1.0. The specification defines the file layout and codec payloads; the Python reference implementation and golden test vectors are used to check compatible implementations.

### Codec choices

| ID | Name | What it means |
|---:|---|---|
| 1 | CRAW Balanced — Legacy | Lossless; deprecated, retained for old recordings. |
| 2 | CRAW Live v1 — Legacy | Lossless; deprecated, retained for old recordings. |
| 3 | CRAW Live | Lossless recording codec. |
| 4 | CRAW Compact — Legacy | Lossless offline codec; deprecated, retained for compatibility. |
| 5 | CRAW Dense | Lossless archive codec. |
| 6 | CRAW Live VL | Lossy; rounds samples below the estimated sensor-noise level. |

Codec IDs are permanent identifiers. Do not save a menu position or display name in place of the ID. Codec 6 is not mathematically lossless: once the noise-level rounding has happened, a decoder cannot restore the original samples. Codecs 1, 2 and 4 remain readable but should not be selected for new recordings.

See [the full format specification](SPEC.md) and [codec and benchmark notes](BENCHMARKS.md) for exact behaviour and evidence. Historical benchmark numbers are measurements of particular inputs and devices, not guarantees of sustained camera recording performance.

## Build and test the reference implementation

From this repository:

```sh
python3 -m unittest discover -s tests
python3 reference/make_vectors.py
```

The first command runs the Python reference tests. The second regenerates the shared golden vectors; review the resulting changes before committing them.

For the phone-side device benchmark harness:

```sh
ci/device_bench.sh
```

The harness builds and runs on a connected device (or a configured remote device), records results under `results/` and compares them with `perf_baseline.json`. Read [BENCHMARKS.md](BENCHMARKS.md) before interpreting or updating a baseline.

## Documentation map

- [Getting started](GETTING_STARTED.md) — install the tools and complete common workflows.
- [Format specification](SPEC.md) — normative container and codec details.
- [Benchmarks](BENCHMARKS.md) — codec registry, test methodology and limits of performance claims.
- [Installer reference](scripts/INSTALLATION.md) — installer options and behaviour.
- [Comparison benchmark](bench/comparison/README.md) — reproducible CRAW/JPEG XL comparison.
- [Development plan](PLAN.md) — current engineering plan and recorded decisions.

## License

The code in this repository is licensed under Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
