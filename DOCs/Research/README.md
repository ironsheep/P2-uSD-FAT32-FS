# Research

Hardware investigations and compatibility research — findings that outlive this
driver and are meant to be useful to anyone working the same ground.

Distinct from `../Analysis/`, which holds working analyses of this driver's own
defects: repo-specific, frequently superseded, and deliberately left unedited.

The two case studies are enumerated in `release.yml` and ship with the driver;
the rest of this folder does not.

## Contents

| Document | Description |
|----------|-------------|
| [SD-CARD-WEDGE-CASE-STUDY.md](SD-CARD-WEDGE-CASE-STUDY.md) | Boot-time bus traffic on shared pins wedges microSD cards, and the one command that clears it |
| [SD-SOCKET-TIMING-CASE-STUDY.md](SD-SOCKET-TIMING-CASE-STUDY.md) | Two microSD sockets on one P2 characterized against each other; the read and write phase maps that came out of it |
| [CRC-ERROR-HANDLING-STUDY.md](CRC-ERROR-HANDLING-STUDY.md) | CRC error handling study |
| [CRC-INDUSTRY-PRACTICE.md](CRC-INDUSTRY-PRACTICE.md) | CRC error handling industry practice and host policy |
| [P2-SMARTPIN-LIVE-UPDATE-REFERENCE.md](P2-SMARTPIN-LIVE-UPDATE-REFERENCE.md) | P2 smart pin live update rules reference |
| [PNY-MICROSD-SPI-ISSUES.md](PNY-MICROSD-SPI-ISSUES.md) | PNY microSD SPI mode compatibility research |
| [SD-SEAM-SCALING-LAWS.md](SD-SEAM-SCALING-LAWS.md) | Which parts of an SD transaction's cost are the driver's and which are the interface's, measured on two scaling axes |
| [SD-BUS-INSTRUMENT-GUIDE.md](SD-BUS-INSTRUMENT-GUIDE.md) | Four wires, four spare pins and one spare cog turn a P2 into a 4-channel logic analyser recording its own SPI bus at one sample per system clock |
| [SD-CAP-FORMAT.md](SD-CAP-FORMAT.md) | The `.cap` capture format: what the P2 emits, what the host extractor verifies before writing a file, and why the digest travels inside it |
| [BENCH-CERTIFICATION-RECORD.md](BENCH-CERTIFICATION-RECORD.md) | The standing record of what has been certified about the measurement rig, with the evidence for each entry -- and what has NOT been |
| [SD-EDGE-MEASUREMENT-RECORD.md](SD-EDGE-MEASUREMENT-RECORD.md) | Edge measurements taken host-side from `.cap` files already on disk, with no hardware used to produce the record |
| [SD-MODE-AND-A2-FEASIBILITY.md](SD-MODE-AND-A2-FEASIBILITY.md) | What native 4-bit SD mode and the A2 performance class would buy over SPI mode, and whether either is reachable |
