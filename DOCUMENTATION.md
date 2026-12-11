# Documentation guide

This page is the entry point for documentation across the five Cinematic RAW Studio repositories.

## Start here

If you are using the software rather than changing its source, begin with the Spec repository's [Getting started guide](GETTING_STARTED.md). It explains installation, opening a recording, working in DaVinci Resolve, exporting files and transferring a take from Android.

## Which repository do I need?

| I want to… | Read |
|---|---|
| Understand the CRAW file format | [SPEC.md](SPEC.md) in this repository |
| Install the desktop tools | [GETTING_STARTED.md](GETTING_STARTED.md) |
| Write CRAW files from an application | [Encoder README](https://github.com/matthew777777/CinematicRAWStudio-Encoder#readme) |
| Read, inspect or verify CRAW files | [Decoder README](https://github.com/matthew777777/CinematicRAWStudio-Decoder#readme) |
| Export CinemaDNG and WAV | [Decoder README](https://github.com/matthew777777/CinematicRAWStudio-Decoder#export-cinemadng-and-audio) |
| Mount a take as a virtual CinemaDNG folder | [Decoder README](https://github.com/matthew777777/CinematicRAWStudio-Decoder#mount-a-take-for-an-editor) |
| Browse, grade or render from a terminal | [TUI README](https://github.com/matthew777777/CinematicRAWStudio-TUI#readme) |
| Edit CRAW footage on Android | [Android README](https://github.com/matthew777777/CinematicRAWStudio-Android#readme) |

## How the pieces fit together

- **Spec** defines the container, metadata and codec payloads. Its reference implementation and golden vectors are the compatibility reference.
- **Encoder** turns camera samples and ancillary data into CRAW chunks.
- **Decoder** reads and validates those chunks and exposes the data to applications and export tools.
- **TUI** uses the Decoder to develop frames and render video on desktop.
- **Android** uses the shared format libraries with its own mobile playback, grading and editing pipeline.

The repositories are separate projects, not five names for the same application. A change to the format may require coordinated updates to the Spec, Encoder, Decoder, TUI and Android integration.

## Technical references

- [Codec registry and benchmark methodology](BENCHMARKS.md)
- [Installer implementation notes](scripts/INSTALLATION.md)
- [Reproducible codec comparison](bench/comparison/README.md)
- [Development plan](PLAN.md)

## Reading benchmark results

A codec benchmark measures the operation named by that benchmark. It does not automatically measure capture stability, complete RAW development, grading, video encoding, filesystem mounting or long-duration thermal behaviour. Check the test device, input footage, codec ID, build configuration, thread count and thermal conditions before comparing results.

## Format status

CRAW is currently draft version 0.2, not a frozen 1.0 standard. The specification is normative for this project version; incompatible payload syntax requires a new codec ID and container changes require an explicit compatibility review.
