# P2 microSD FAT32 Filesystem

A high-performance FAT32-compliant microSD card filesystem driver for the Parallax Propeller 2 (P2) microcontroller. ([Why FAT32?](#why-fat32))

![Project Status](https://img.shields.io/badge/status-active-brightgreen)
![Platform](https://img.shields.io/badge/platform-Propeller%202-blue)
![License](https://img.shields.io/badge/license-MIT-green)

> **1.9.1 is an early release of 2.0.0, and likely incomplete.** It carries every change the
> documents describe as v2.0.0: wherever they say v2.0.0, that change is in 1.9.1. Read the
> [v2.0.0 migration guide](DOCs/MIGRATION-GUIDE-v2.0.0.md) before upgrading. Further driver changes
> are planned before 2.0.0 itself.

## Overview

This project provides a robust, high-performance SD card driver for the P2 microcontroller with full FAT32 filesystem support. The driver uses P2 smart pins for hardware-accelerated SPI communication and supports multiple simultaneous file handles.

## Features

- **FAT32 Filesystem Support**: Full read/write access to FAT32-formatted SD cards
- **High-Performance SPI**: Smart pin hardware acceleration with streamer DMA
- **Multi-File Handles**: Up to 6 simultaneous file and directory handles (configurable)
- **Cross-OS Compatibility**: Works with cards formatted on Windows, macOS, and Linux
- **SDHC/SDXC Support**: Block-addressed cards tested up to 128GB (reformatted as FAT32)
- **CRC Validation**: CRC-16 computed and checked on every sector read and every card-register read. Single-block reads retry, then report `E_CRC_ERROR`; multi-block reads stop and return a short count; register reads retry once, then report. Write CRCs are computed and sent, and only the card can verify them -- which it does when its CRC checking is on (next item). A single-block write the card refuses for a bad CRC is sent again, then reported as `E_WRITE_REJECTED`; a multi-block write that meets a block the card refuses on CRC stops the transfer, writes that block again as a single block and carries on with the rest, and reports `E_CRC_ERROR` with the count that landed only when the block cannot be written. Cards that return a placeholder CRC instead of computing one are detected at mount and have read-CRC checking disabled for that card.
- **Card-side CRC checking (CMD59)**: every command frame carries its own CRC-7. Mount probes each card with a deliberately wrong CRC and reports through `cardCapabilities()` whether it actually enforces. **On a card that does, mount leaves the card's CRC checking on**, and that covers write data as well as commands: measured on a card in the test rig, a block sent with a wrong CRC is stored silently with checking off and refused with it on. Cards that do not prove enforcement, that misbehave under it, or that fake their read CRC are left with checking off -- the state the SPI interface powers up in. With `SD_INCLUDE_ADVANCED`, `setCommandCRCChecking()` turns it on or off by hand and `commandCRCChecking()` reports which is in force. `stop()` turns it back off, handing the card back as it powered up.
- **Directory Operations**: Create, navigate, and enumerate directories (index-based and handle-based)
- **File Operations**: Create, open, read, write, seek, rename, delete
- **Live Timestamps**: `setDate()`/`getDate()`: a clock measured from the system counter, kept for the driver session, for file creation and modification stamps
- **Auto-Flush**: Dirty handles flushed after 200ms idle — protects against card removal data loss
- **Bounded Card Waits**: every wait the driver makes on the card is bounded (a busy gives up at a ceiling, 2000 ms by default and settable with `SD_INCLUDE_ADVANCED`), and a call that leaves the card not idle is recovered and run once more inside the call; a card the driver cannot recover returns `E_CARD_NEEDS_POWER_CYCLE` -- `unmount()`, remove power from the card (reseating alone does not help), `mount()`, then check the volume. `stop()` hands the card back idle and returns the outcome. See the [Error Handling Guide](DOCs/ERROR-HANDLING-GUIDE.md)
- **Non-Blocking Async I/O**: Optional `startReadHandle()`/`startWriteHandle()`, with `isComplete()`, `getResult()` and `cancelAsync()`, for overlapping computation with SD I/O (`SD_INCLUDE_ASYNC`)
- **Defragmentation**: `compactFile()` relocates fragmented files into contiguous clusters; `createFileContiguous()` pre-allocates contiguous space (`SD_INCLUDE_DEFRAG`)
- **Built-in Card Formatter**: Format any SD card as FAT32 directly from the P2 — no PC required
- **Filesystem Repair**: Two tools sharing one four-pass engine — `audit` (read-only) and `fsck` (repairs)
- **Multi-Cog Safe**: Dedicated worker cog serving calls from any cog, first come, first served
- **Per-Cog Working Directory**: Each cog maintains its own CWD for safe concurrent navigation
- **Regression Tested**: 635 automated tests across 30 test suites, certified on two cluster geometries

## Documentation

| Document | Description |
|----------|-------------|
| **[Driver Tutorial](DOCs/SD-CARD-DRIVER-TUTORIAL.md)** | Complete guide with practical examples — start here |
| **[Driver Theory of Operations](DOCs/SD-CARD-DRIVER-THEORY.md)** | Architecture, handle system, SPI engine, and internals |
| **[Error Handling Guide](DOCs/ERROR-HANDLING-GUIDE.md)** | Detecting and responding to every error the driver reports |
| **[Conditional Compilation Guide](DOCs/CONDITIONAL-COMPILATION-GUIDE.md)** | Feature flags and what each one adds |
| **[Migration Guide v2.0.0](DOCs/MIGRATION-GUIDE-v2.0.0.md)** | Moving to v2.0.0 — read this when upgrading. From v1.6.1, read the v1.7.0 guide below first |
| **[Migration Guide v1.7.0](DOCs/MIGRATION-GUIDE-v1.7.0.md)** | Moving from v1.6.x (v1.7.0 was not released; v1.6.1 code reads this, then the v2.0.0 guide) |
| **[Migration Guide v1.2.0](DOCs/MIGRATION-GUIDE-v1.2.0.md)** | Moving from v1.0/v1.1 error-code patterns |
| **[SPI Phase-Margin API](DOCs/SPI-PHASE-MARGIN-API.md)** | Diagnostic timing knobs for unfamiliar boards and sockets |
| **[Changelog](CHANGELOG.md)** | Release history |
| **[Driver Evolution v1.6.0–v1.7.0](DOCs/DRIVER-EVOLUTION-v1.6.0-to-v1.7.0.md)** | Technical account of the defects fixed across three releases (v1.7.0 was not released; its fixes ship in v2.0.0), and why the obvious guards missed them |
| **[Case Study: The Card That Would Not Start](DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md)** | Full root-cause study of cards wedged by boot-time traffic on shared pins — evidence, the theories that were wrong, and the one-command fix |
| **[Case Study: What a Socket Costs](DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md)** | How two microSD sockets on one board were measured against each other — the read and write phase maps that came out of it, and the driver defaults they changed |
| **[Card Performance](DOCs/SD-CARD-PERFORMANCE.md)** | SD card selection guide and ranked performance comparisons |
| **[Card Catalog](DOCs/cards/CARD-CATALOG.md)** | All tested cards with register data and throughput |
| **[FAT32 API Concepts](DOCs/Reference/FAT32-API-CONCEPTS-REFERENCE.md)** | FAT32 background for embedded developers |
| **[Utilities Guide](DOCs/SD-CARD-UTILITIES.md)** | Standalone utility programs (format, audit, fsck, benchmark) |
| **[Utility Internals](DOCs/Utils/)** | Theory of operations for each utility |
| **[Regression Testing](src/regression-tests/README.md)** | Test infrastructure, 635 tests across 30 suites (as of v2.0.0) |
| **[Example Programs](src/EXAMPLES/README.md)** | Compilable examples: read/write, data logger, directory walk, multi-cog |
| **[Demo Shell](src/DEMO/README.md)** | Full-featured terminal shell with card formatting, filesystem repair, file management, and benchmarking |

## Prerequisites

### Toolchain

- **pnut-ts** and **pnut-term-ts** — Command-line Spin2 compiler and terminal. See detailed install instructions for **[macOS](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-macOS.md#installing-pnut-term-ts-on-macos)**, **[Windows](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-win.md#installing-pnut-term-ts-on-windows)**, and **[Linux/RPi](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-RPi.md#installing-pnut-term-ts-on-rpilinux)**

## Hardware Requirements

- Parallax Propeller 2 (P2) microcontroller
- P2 Edge Module ([P2-EC](https://www.parallax.com/product/p2-edge-module/) or [P2-EC32MB](https://www.parallax.com/product/p2-edge-module-32mb/))
- microSD Add-on Board ([#64009](https://www.parallax.com/product/micro-sd-card-add-on-board/)) - provides the microSD card slot
- microSD card (SDHC or SDXC — format with the included [format utility](src/UTILS/SD_format_card.spin2) or any OS formatter)

### Default Pin Configuration (P2 Edge)

| Signal | Pin | Description |
|--------|-----|-------------|
| CS (DAT3) | P60 | Chip Select |
| MOSI (CMD) | P59 | Master Out, Slave In |
| MISO (DAT0) | P58 | Master In, Slave Out |
| SCK (CLK) | P61 | Serial Clock |

The microSD add-on board plugs into any P2 8-pin header group. See the [Driver Tutorial](DOCs/SD-CARD-DRIVER-TUTORIAL.md#using-a-different-8-pin-header-group) for pin reassignment and a complete header group reference table.

The regression suites in `src/regression-tests/` run their tests on cog 1 under a cog-0 observer, with the driver worker on cog 2 and a bus-monitor cog (idle unless armed) on cog 7; a build that arms the monitor before the first mount has the worker on cog 6, because a new cog goes first to a free cog whose even/odd partner is running. They also move the debugger's receive pin to P54, so P54 must be free on your board when you run them. The suite shape is in [`src/regression-tests/README.md`](src/regression-tests/README.md).

## Quick Start

```spin2
OBJ
    sd : "micro_sd_fat32_fs"

CON
    SD_CS   = 60
    SD_MOSI = 59
    SD_MISO = 58
    SD_SCK  = 61

PUB main() | handle, buffer[128], bytes_read
    ' Mount the SD card
    if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
        debug("Mount failed!")
        return

    ' Read a file using handle-based API
    handle := sd.openFileRead(@"CONFIG.TXT")
    if handle >= 0
        bytes_read := sd.readHandle(handle, @buffer, 512)
        sd.closeFileHandle(handle)
        debug("Read ", udec(bytes_read), " bytes")

    ' Create and write a file
    handle := sd.createFileNew(@"OUTPUT.TXT")
    if handle >= 0
        sd.writeHandle(handle, @"Hello, P2!", 10)
        sd.closeFileHandle(handle)

    ' Unmount when done
    sd.unmount()
```

For multi-file operations, directory navigation, and the full API reference, see the [Driver Tutorial](DOCs/SD-CARD-DRIVER-TUTORIAL.md).

## Performance

Measured at 350 MHz sysclk with 25 MHz SPI, smart pin hardware acceleration, streamer DMA, and multi-sector commands (CMD18/CMD25):

| Operation | SanDisk Industrial 16GB | Lexar Blue 128GB | Amazon Basics 64GB | Samsung PRO Endurance 128GB |
|-----------|:-:|:-:|:-:|:-:|
| File Read (256KB) | 745 KB/s | **1,444 KB/s** | 1,386 KB/s | 1,419 KB/s |
| File Write (32KB) | 321 KB/s | 616 KB/s | **774 KB/s** | 758 KB/s |
| Raw Multi-sector Read (32KB) | 2,393 KB/s | 2,420 KB/s | 2,425 KB/s | **2,427 KB/s** |
| Raw Multi-sector Write (32KB) | 2,170 KB/s | 2,275 KB/s | 2,305 KB/s | **2,319 KB/s** |
| Mount | 486 ms | 400 ms | 233 ms | 243 ms |

Raw SPI efficiency reaches 80% of theoretical maximum (2,427 / 3,052 KB/s). Multi-sector commands provide 46-69% improvement over single-sector operations. 23 cards tested across 9 manufacturers — see [Card Performance](DOCs/SD-CARD-PERFORMANCE.md) for ranked comparisons and card selection guidance.

> **Sysclk and performance:** Formal driver support is up to 320 MHz (Parallax's documented PLL maximum): the driver runs at any system clock that supports the 25 MHz SPI rate, up to 320 MHz. The project's internal testing goes up to 340 MHz. At 250 MHz the SPI clock is exactly 25 MHz; at 320 MHz the half-period rounds up to 7 system clocks and the SPI clock is 22.857 MHz. High speed runs at sysclk / 8 (40 MHz at 320 MHz), so the clock that gives an exact 25 MHz at default speed (300 MHz) is not the one that gives the fastest high speed (320 MHz); see [Choosing the system clock](DOCs/SD-CARD-PERFORMANCE.md#choosing-the-system-clock-default-speed-against-high-speed). A higher sysclk reduces Spin2 inter-transfer overhead between SPI bursts (the table above was measured at 350 MHz against 250 MHz, a 10-20% file-throughput difference). For best performance, use `_CLKFREQ = 320_000_000`. Tested clean to 340 MHz on two P2 boards; at 350 MHz one of the two boards' hub RAM returned wrong bits, so 350 MHz is not supported. See the [Performance Guide](DOCs/SD-CARD-PERFORMANCE.md) for detailed analysis.

> **Socket timing:** Two sockets wired to the same P2 can differ measurably in signal timing — on our bench, an external header-wired adapter adds a ~3 ns-class round-trip delay over the P2 Edge module's onboard socket. At the standard 25 MHz both carry wide margin, but a card that is itself timing-marginal may misbehave in one socket and work in the other. If you see socket-dependent card behavior, see [Socket Timing Differences](DOCs/SD-CARD-PERFORMANCE.md#8-socket-timing-differences) and the *Receive Alignment and Socket Timing* section of the [Theory of Operations](DOCs/SD-CARD-DRIVER-THEORY.md); the full characterization — how the two sockets were measured, the read and write phase maps, and the recipe for measuring your own board — is in [Case Study: What a Socket Costs](DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md). Since v2.0.0 the read-path alignment sits at the centre of its measured passing band rather than the lower edge, which equalises read margin between sockets. The one socket-dependent failure we had under investigation turned out not to be a timing effect at all: it was a card left mid-transfer by the boot sequence on shared flash/microSD pins, and v2.0.0 fixes it at card initialisation. The full investigation is written up in [Case Study: The Card That Would Not Start](DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md).

## Project Structure

```
P2-uSD-FAT32-FS/
├── src/                        # Driver and application source
│   ├── micro_sd_fat32_fs.spin2     # The SD card driver
│   ├── isp_mem_strings.spin2       # String formatting (shared: demo shell + utilities)
│   ├── isp_stack_check.spin2       # Stack usage diagnostic
│   ├── UTILS/                      # Standalone utility programs
│   │   ├── SD_format_card.spin2           # FAT32 card formatter
│   │   ├── SD_card_identify.spin2         # Card identification summary and catalog lines
│   │   ├── SD_card_characterize.spin2     # Card register reader (CID/CSD/SCR)
│   │   ├── SD_performance_benchmark.spin2 # Read/write throughput bench
│   │   ├── SD_FAT32_audit.spin2           # Filesystem validator (read-only)
│   │   ├── SD_FAT32_fsck.spin2            # Filesystem check & repair
│   │   ├── isp_format_utility.spin2       # FAT32 format library
│   │   ├── isp_fsck_utility.spin2         # Combined FSCK + Audit library
│   │   ├── isp_card_ids.spin2             # Card register CRC-7 and vendor table (identify library)
│   │   ├── isp_machine_lines.spin2        # Machine-readable line formatter (identify library)
│   │   ├── isp_boot_records.spin2         # Boot-record readers (identify library)
│   │   └── isp_string_fifo.spin2          # Inter-cog string FIFO
│   ├── EXAMPLES/                    # Compilable example programs
│   │   ├── SD_example_read_write.spin2    # Basic file read/write
│   │   ├── SD_example_data_logger.spin2   # Append-mode logging with sync
│   │   ├── SD_example_directory_walk.spin2 # Directory operations
│   │   └── SD_example_multicog.spin2      # Multi-cog concurrent access
│   ├── DEMO/                       # Interactive demo application
│   │   ├── SD_demo_shell.spin2        # Terminal shell (dir, cd, type, etc.)
│   │   └── isp_serial_singleton.spin2 # Serial terminal driver
│   └── regression-tests/          # Regression test suite (635 tests as of v2.0.0)
│       ├── SD_RT_*_tests.spin2        # 30 test files (mount, file ops, seek, fatchain, write integrity, async, defrag, guard limbs, etc.)
│       ├── isp_rt_utilities.spin2     # Shared test framework
│       ├── isp_rt_filemap.spin2       # Raw file-map oracle the suites judge by
│       ├── isp_rt_cards.spin2         # What each catalog card is known to support, and the write gate
│       ├── isp_rt_watch.spin2         # Hub-memory write watch the framework uses
│       ├── isp_rt_clockprobe.spin2    # Holder and sampler cogs the clock suites probe with
│       ├── isp_bus_monitor.spin2      # SD-bus capture cog (cog 7), compiled idle into every suite
│       └── TestCard/                  # Test card setup and validation
│
├── diagnostic-tests/           # Characterization & diagnostic tests
│   ├── SD_card_info_tests.spin2         # Struct-based register access
│   ├── SD_diag_fsck_window_test.spin2   # FSCK windowed bitmap diagnostic
│   ├── SD_freq_sweep_tests.spin2        # SPI frequency sweep (15-25 MHz)
│   └── SD_spi_limit_test.spin2          # Single SPI frequency probe
│
├── tools/                      # Build and test scripts
│   └── run_test.sh                 # Test runner (compile + download + capture)
│
├── DOCs/                       # Documentation
│   ├── SD-CARD-DRIVER-TUTORIAL.md   # Complete guide with examples
│   ├── SD-CARD-DRIVER-THEORY.md     # Architecture and driver internals
│   ├── SD-CARD-PERFORMANCE.md       # Card selection and performance rankings
│   ├── SD-CARD-UTILITIES.md            # Utility program documentation
│   ├── Analysis/                    # Design explorations and studies
│   ├── cards/                       # Per-card data sheets and catalog
│   ├── Decisions/                   # Architecture decision records
│   ├── Plans/                       # Active plans
│   ├── Reference/                   # Technical references and guides
│   ├── Research/                    # Hardware research and investigations
│   └── Utils/                       # Utility theory of operations
```

## Known Limitations

- **8.3 filenames only** — no long filename (LFN) support
- **SDXC cards need reformatting** — cards >32 GB ship as exFAT; use the included format utility (no PC needed)
- **Files up to 4 GB − 256 bytes** — FAT32 allows 4 GB − 1, but the driver keeps the top 255 sizes for its error codes, so `isHandleError()` is always exact. A file another system wrote at 4 GB − 255 to 4 GB − 1 bytes cannot be opened (`E_FILE_TOO_LARGE`); it still lists and can be deleted or renamed. When splitting large files for a card the P2 will read, use a piece size below 4 GB − 256. See [Sizes and positions](DOCs/ERROR-HANDLING-GUIDE.md#sizes-and-positions-are-unsigned-up-to-4-gb--256)
- **SPI mode only** — no SD native 4-bit bus mode
- **25 MHz SPI by default** — the SD specification's SPI-mode ceiling, and where the driver clamps. CMD6 High Speed mode does work on many cards (three of four modern cards retested negotiate it, reaching 43.75 MHz at 350 MHz sysclk, with sequential reads gaining up to 47%), but it is opt-in via `attemptHighSpeed()` and the driver never negotiates it automatically — write behaviour at that clock varies by card and is under investigation. See [Key Observations](DOCs/SD-CARD-PERFORMANCE.md#7-key-observations).

### Card Size Support

The driver's goal is full support for cards up to **2 TB** (the FAT32 and SDXC maximum defined by the Microsoft FAT32 specification and SD Physical Layer Specification). Tested with cards up to **128 GB** across 23 cards from 9 manufacturers.

The FSCK utility provides full cluster-chain validation on cards of any size. For cards exceeding approximately 64 GB, a windowed bitmap approach processes the cluster space in 2M-cluster passes, extending full 4-pass validation (chain integrity, cross-link detection, lost cluster recovery, FAT sync) to any card.

> **Right-size your card.** Larger cards mean larger FAT tables, longer mount times, and longer FSCK scans. Choose the smallest card that comfortably meets your storage needs. For most embedded applications, 8–32 GB provides ample capacity with the best overall performance. See the [Card Performance Guide](DOCs/SD-CARD-PERFORMANCE.md#right-sizing-your-card) for details.

---

## Why FAT32?

*Our storage subsystem uses FAT32 rather than exFAT to avoid the patent and licensing constraints that still apply to exFAT in commercial products. exFAT remains covered by Microsoft intellectual property, and compliant implementations are generally expected to be licensed, which can add cost, legal complexity, and contractual obligations that are disproportionate for many embedded systems. In contrast, the relevant FAT patents (including those covering long filenames) have expired, so a clean-room FAT32 implementation can be shipped royalty-free, making it a safer and more predictable choice from an IP and compliance standpoint.*

*Technically, FAT32 also remains the most broadly compatible filesystem for removable media in the embedded space. It is supported by virtually all major desktop and mobile operating systems, works out of the box with common SD and microSD cards up to 32 GB, and has a relatively small code and RAM footprint -- important advantages on microcontrollers. By standardizing on FAT32, our driver delivers simple integration, excellent cross-platform interoperability, and a clear legal posture, which together make it a practical and low-risk foundation for products that need removable storage without the overhead of exFAT licensing.*

---

## Credits

- **Original Driver Concept**: Chris Gadd (OB4269 from Parallax OBEX)
- **Driver Development**: Stephen M. Moraco, Iron Sheep Productions

## License

MIT License - See [LICENSE](LICENSE) for details.

---

*Part of the Iron Sheep Productions Propeller 2 Projects Collection*
