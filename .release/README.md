# P2 SD Card Driver

A high-performance FAT32-compliant microSD card filesystem driver for the Parallax Propeller 2 (P2) microcontroller.

> **1.9.1 is an early release of 2.0.0, and likely incomplete.** It carries every change the
> documents describe as v2.0.0: wherever they say v2.0.0, that change is in 1.9.1. Read the
> v2.0.0 migration guide before upgrading. Further driver changes are planned before 2.0.0 itself.

## What's in this Package

```
sd-card-driver/
├── README.md                           This file
├── LICENSE                             MIT License
├── CHANGELOG.md                        Release history
├── SD-CARD-DRIVER-TUTORIAL.md          Complete guide with examples
│
├── DOCs/                               Reference documentation
│   ├── SD-CARD-DRIVER-THEORY.md           Architecture and driver internals
│   ├── ERROR-HANDLING-GUIDE.md            Every error the driver reports, and what to do
│   ├── CONDITIONAL-COMPILATION-GUIDE.md   Feature flags and what each adds
│   ├── SD-CARD-PERFORMANCE.md             Card selection and performance rankings
│   ├── SD-CARD-UTILITIES.md               Format, audit, fsck, characterize, benchmark
│   ├── MIGRATION-GUIDE-v2.0.0.md          Upgrading to v2.0.0 (read this first)
│   ├── MIGRATION-GUIDE-v1.7.0.md          Upgrading from v1.6.x (v1.7.0 was not released; read before the v2.0.0 guide)
│   ├── MIGRATION-GUIDE-v1.2.0.md          Upgrading from v1.0/v1.1
│   ├── SPI-PHASE-MARGIN-API.md            Diagnostic timing knobs
│   ├── DRIVER-EVOLUTION-v1.6.0-to-v1.7.0.md  What was wrong, and what fixed it (v1.7.0 was not released)
│   ├── Research/                          Findings that outlive this driver
│   │   ├── SD-CARD-WEDGE-CASE-STUDY.md    Root-cause study: cards wedged by boot-time bus traffic
│   │   └── SD-SOCKET-TIMING-CASE-STUDY.md Socket timing characterization: read/write phase maps
│   └── images/                            Card photos for purchase recommendations
│
└── src/                                Driver and application source
    ├── micro_sd_fat32_fs.spin2            The SD card driver
    ├── isp_stack_check.spin2              Worker cog stack usage monitor
    ├── isp_mem_strings.spin2              String formatting (shared: demo shell + utilities)
    ├── EXAMPLES/                          Compilable example programs
    │   ├── README.md                         Build instructions
    │   ├── SD_example_read_write.spin2       Basic file read/write
    │   ├── SD_example_data_logger.spin2      Append-mode logging with sync
    │   ├── SD_example_directory_walk.spin2   Directory operations
    │   └── SD_example_multicog.spin2         Multi-cog concurrent access
    ├── DEMO/                              Interactive terminal shell
    │   ├── README.md                         Build and usage guide
    │   ├── SD_demo_shell.spin2               Shell application
    │   └── isp_serial_singleton.spin2        Serial terminal driver
    ├── UTILS/                             Standalone utility programs
    │   ├── README.md                         Full utility documentation
    │   ├── SD_format_card.spin2              FAT32 card formatter
    │   ├── isp_format_utility.spin2          FAT32 format library
    │   ├── SD_card_identify.spin2            Card identification summary and catalog lines
    │   ├── isp_card_ids.spin2                Card register CRC-7 and vendor table (identify library)
    │   ├── isp_machine_lines.spin2           Machine-readable line formatter (identify library)
    │   ├── isp_boot_records.spin2            Boot-record readers (identify library)
    │   ├── SD_card_characterize.spin2        Card register reader
    │   ├── SD_performance_benchmark.spin2    Throughput measurement
    │   ├── SD_FAT32_audit.spin2              Filesystem validator (read-only)
    │   ├── SD_FAT32_fsck.spin2               Filesystem check & repair
    │   ├── isp_fsck_utility.spin2            Combined FSCK + Audit library (runs in temp cog)
    │   └── isp_string_fifo.spin2             Lock-free inter-cog string FIFO
    └── regression-tests/                  Regression test suite
        ├── README.md                         Test infrastructure guide
        ├── SD_RT_*_tests.spin2               30 test suites (635 tests)
        ├── isp_rt_utilities.spin2            Shared test framework
        ├── isp_rt_filemap.spin2              Raw file-map oracle the suites judge by
        ├── isp_rt_cards.spin2                What each catalog card is known to support, and the write gate
        ├── isp_rt_watch.spin2                Hub-memory write watch the framework uses
        ├── isp_rt_clockprobe.spin2           Holder and sampler cogs the clock suites probe with
        └── isp_bus_monitor.spin2             SD-bus capture cog (cog 7), compiled idle into every suite
```

## Prerequisites

### Toolchain (choose one)

- **Flexspin** — Open-source Spin2/PASM2/C compiler ([GitHub](https://github.com/totalspectrum/flexprop))
- **Spin Tools IDE** — Cross-platform Spin2/PASM2 IDE ([MaccaSoft](https://maccasoft.com/en/spin-tools-ide/))
- **Propeller Tool** — Parallax's official IDE ([Downloads](https://www.parallax.com/propeller-tool/))
- **pnut-ts + pnut-term-ts** — Command-line Spin2 compiler and terminal. See detailed install instructions for **[macOS](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-macOS.md#installing-pnut-term-ts-on-macos)**, **[Windows](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-win.md#installing-pnut-term-ts-on-windows)**, and **[Linux/RPi](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-RPi.md#installing-pnut-term-ts-on-rpilinux)**

### Hardware

- Parallax Propeller 2 (P2 Edge or P2 board with microSD add-on) connected via USB

## Quick Start

### Using the Driver in Your Project

Copy `src/micro_sd_fat32_fs.spin2` into your project directory, then:

```spin2
OBJ
    sd : "micro_sd_fat32_fs"

CON
    SD_BASE = 56                      ' Base pin of 8-pin header group
    SD_SCK  = SD_BASE + 5             ' Serial Clock
    SD_CS   = SD_BASE + 4             ' Chip Select
    SD_MOSI = SD_BASE + 3             ' Master Out, Slave In
    SD_MISO = SD_BASE + 2             ' Master In, Slave Out

PUB main() | handle, buffer[128], bytes_read
    if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
        debug("Mount failed: ", sdec_(sd.error()))
    else
        handle := sd.openFileRead(@"CONFIG.TXT")
        if handle < 0
            debug("Open failed: ", sdec_(handle))
        else
            repeat
                bytes_read := sd.readHandle(handle, @buffer, 512)
                if bytes_read <= 0
                    quit                      ' 0 is end of file; negative is a failure
                process(@buffer, bytes_read)

            if bytes_read < 0
                debug("Read failed: ", sdec_(sd.handleError(handle)))

            sd.closeFileHandle(handle)

        sd.unmount()
```

Every method that can fail returns `SUCCESS` (0) or a negative error code — never a
boolean, so compare against 0 rather than testing truthiness. See
[ERROR-HANDLING-GUIDE.md](DOCs/ERROR-HANDLING-GUIDE.md).

Every wait the driver makes on the card is bounded. A call that meets a fault that leaves the
card not idle ends what the card may be doing, re-initialises and proves the card, and runs once
more, all inside the call. A busy that outlasts the busy ceiling (2000 ms by default, settable with `SD_INCLUDE_ADVANCED`), or a card
the driver cannot recover, returns `E_CARD_NEEDS_POWER_CYCLE`: `unmount()`, remove power from
the card (reseating alone does not help), `mount()`, then check the volume. `stop()` hands the
card back idle and returns the outcome.

### Running the Demo Shell

```bash
cd src/DEMO/
pnut-ts -I .. -I ../UTILS SD_demo_shell.spin2
pnut-term-ts -r SD_demo_shell.bin
```

Make sure pnut-term-ts is configured for 2,000,000 baud serial in its settings. See `src/DEMO/README.md` for full usage.

### Running a Utility

```bash
cd src/UTILS/
pnut-ts -d -I .. SD_card_characterize.spin2
pnut-term-ts -r SD_card_characterize.bin
```

See `src/UTILS/README.md` for all available utilities.

## Hardware

The microSD add-on board connects to any 8-pin header group on the P2. Pins are offsets from the base pin:

| Offset | Signal | Description |
|--------|--------|-------------|
| +5 | CLK (SCK) | Serial Clock |
| +4 | CS (DAT3) | Chip Select |
| +3 | MOSI (CMD) | Master Out, Slave In |
| +2 | MISO (DAT0) | Master In, Slave Out |
| +1 | Insert Detect | Active low when card inserted (not used by driver) |

The default configuration uses base pin 56 (P2 Edge Module), giving pins P58-P61.

> **System clock:** Formal driver support is up to 320 MHz (Parallax's documented PLL maximum): the driver runs at any system clock that supports the 25 MHz SPI rate, up to 320 MHz. The project's internal testing goes up to 340 MHz, tested clean on two P2 boards; at 350 MHz one of the two boards' hub RAM returned wrong bits, so 350 MHz is not supported. At 320 MHz the SPI clock is 22.857 MHz (a half-period of 7 system clocks); at 250 or 300 MHz it is exactly 25 MHz. High speed runs at sysclk / 8 (40 MHz at 320 MHz), so the clock that gives an exact 25 MHz at default speed (300 MHz) is not the one that gives the fastest high speed (320 MHz); see [Choosing the system clock](DOCs/SD-CARD-PERFORMANCE.md#choosing-the-system-clock-default-speed-against-high-speed).

> **Socket timing:** Two sockets wired to the same P2 can differ measurably in signal timing — on our bench, an external header-wired adapter adds a ~3 ns-class round-trip delay over the P2 Edge module's onboard socket. At the standard 25 MHz both carry wide margin, but a card that is itself timing-marginal may misbehave in one socket and work in the other. If you see socket-dependent card behavior, see the Socket Timing Differences section of the [Card Performance](DOCs/SD-CARD-PERFORMANCE.md) guide and the *Receive Alignment and Socket Timing* section of the [Theory of Operations](DOCs/SD-CARD-DRIVER-THEORY.md); the full characterization — how the two sockets were measured, the read and write phase maps, and the recipe for measuring your own board — is in [Case Study: What a Socket Costs](DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md). Since v2.0.0 the read-path alignment sits at the centre of its measured passing band rather than the lower edge, which equalises read margin between sockets. The one socket-dependent failure we had under investigation turned out not to be a timing effect at all: it was a card left mid-transfer by the boot sequence on shared flash/microSD pins, and v2.0.0 fixes it at card initialisation. The full investigation is written up in [Case Study: The Card That Would Not Start](DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md).

## Documentation

| Document | Description |
|----------|-------------|
| [Tutorial](SD-CARD-DRIVER-TUTORIAL.md) | Complete guide with practical examples |
| [Theory of Operations](DOCs/SD-CARD-DRIVER-THEORY.md) | Architecture, handle system, SPI internals |
| [Error Handling Guide](DOCs/ERROR-HANDLING-GUIDE.md) | Detecting and responding to every error the driver reports |
| [Conditional Compilation](DOCs/CONDITIONAL-COMPILATION-GUIDE.md) | Feature flags and what each one adds |
| [Card Performance](DOCs/SD-CARD-PERFORMANCE.md) | Card selection, identification, and performance rankings |
| [Utilities](DOCs/SD-CARD-UTILITIES.md) | Format, audit, fsck, characterize, benchmark |
| [Migration to v2.0.0](DOCs/MIGRATION-GUIDE-v2.0.0.md) | Moving to v2.0.0 — read this first when upgrading. From v1.6.1, read the v1.7.0 guide below first |
| [Migration to v1.7.0](DOCs/MIGRATION-GUIDE-v1.7.0.md) | Moving from v1.6.x (v1.7.0 was not released; v1.6.1 code reads this, then the v2.0.0 guide) |
| [Migration to v1.2.0](DOCs/MIGRATION-GUIDE-v1.2.0.md) | Moving from v1.0/v1.1 error-code patterns |
| [SPI Phase-Margin API](DOCs/SPI-PHASE-MARGIN-API.md) | Diagnostic timing knobs for unfamiliar boards and sockets |
| [Driver Evolution v1.6.0–v1.7.0](DOCs/DRIVER-EVOLUTION-v1.6.0-to-v1.7.0.md) | Technical account of the defects fixed across three releases (v1.7.0 was not released; its fixes ship in v2.0.0) |
| [Case Study: The Card That Would Not Start](DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md) | Root-cause study of cards wedged by boot-time traffic on shared pins, and the one-command fix |
| [Case Study: What a Socket Costs](DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md) | Measuring two microSD sockets against each other: the read and write phase maps, and the defaults they set |

## Regression Tests

The regression test suite (635 tests across 30 test files) is included in `src/regression-tests/`. Each test compiles with pnut-ts and runs on P2 hardware, producing pass/fail results via debug output. Every suite runs its tests on cog 1 under a cog-0 observer, with the driver worker on cog 2 and a bus-monitor cog (idle unless armed) on cog 7 (a build that arms the monitor before the first mount has the worker on cog 6, because a new cog goes first to a free cog whose even/odd partner is running), and every suite moves the debugger's receive pin to P54, so P54 must be free on your board. The suite shape is in `src/regression-tests/README.md`.

## License

MIT License

Copyright (c) 2026 Iron Sheep Productions, LLC
