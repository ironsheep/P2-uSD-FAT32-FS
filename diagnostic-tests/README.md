# Diagnostic Tests

Internal-only test programs for characterizing SD card behavior and debugging driver issues. Not included in release packages.

> **Who this is for:** us — developers/maintainers, **not** the user. These are instruments for probing card behavior and debugging the driver. Occasionally we hand one to a user to run so they can send us deeper results, but they are **never shipped** (excluded from the release bundle). A tool meant for the user belongs in [`src/UTILS/`](../src/UTILS/); an automated pass/fail suite belongs in [`src/regression-tests/`](../src/regression-tests/).

> **Note:** This directory is a candidate for removal. Most of these utilities served a specific debugging purpose and have limited ongoing value beyond serving as examples of how to probe card behavior.

| File | Purpose |
|------|---------|
| `SD_card_info_tests.spin2` | Card identification and register dump |
| `SD_diag_cmd13_capture.spin2` | CMD13 framing analysis (pre-capture + post-capture byte streams) |
| `SD_diag_fsck_window_test.spin2` | FSCK windowed bitmap validation for large cards |
| `SD_freq_sweep_tests.spin2` | SPI frequency sweep to find card limits |
| `SD_spi_limit_test.spin2` | SPI timing margin testing |
| `SD_stack_depth_test.spin2` | Worker cog stack high-water mark measurement |
| `SD_speed_characterize.spin2` | Maximum SPI speed tester + the card catalog's throughput source. **Two arms:** default = CATALOG (no DEBUG/INSTRUMENT, measures the shipped driver, requests above the card ceiling are clamped); `-D OVERSPEED_ARM` = probe above the ceiling, throughput NOT catalog-quotable. |
| `SD_frequency_characterize.spin2` | Sysclk frequency tester (moved from src/UTILS/) |
| `SD_pad_map.spin2` | The write-streamer pad map and read phase sweep at a fixed set of rungs of the build's clock (the default rate; every half-period above it up to 16; hp 20 and 32; hp 64, 160 and the identification rate over two windows of pads; and hp 4 in verified high-speed mode), not at every half-period. Each point is judged twice -- by the card's own CRC-16 refusal with CMD59 on, and by a CRC-checked byte-by-byte read of what it stored with CMD59 off -- and the two must agree, or the instrument is BROKEN. Prints per-rung shape, residue against the rule's `-6 mod hp` model, the rule's pad and its margin, and the read band, then `instrument ok` (with a parenthesis when no rung was mapped or claimed, or no high-speed rung was mapped) or `instrument BROKEN`. Build with one `-D SD_TEST_CLK_<MHz>` per clock; `-D PADMAP_MUTATE` must print BROKEN. Writes ten scratch sectors from `utils.scratchRegion()` only; refuses never-format, dummy-CRC and non-CRC-checking cards. |
| `SD_write_after_resend_probe.spin2` | Raw-mode probe of a clean write that immediately follows a forced-bad-CRC write the driver re-sent (A: back to back, B: with a read between, C: clean control), interleaved, N iterations each; prints only deviating iterations plus per-arm summaries by diag code, R1 and token. Needs the card's CRC checking on for arms A and B. |
| `SD_macca_diagnostic.spin2` | (v1) Marginal-card diagnostic with decision-tree branching gated on `sd.mount()`. Superseded by v2/v3; kept as historical artifact. |
| `SD_macca_diagnostic_v2.spin2` | (v2) Mount-free read/write channel certification. Uses `initCardOnly()` so cards that fail to mount can still be diagnosed. 6×6 sysclk × SPI matrix with write-time instrumentation and confirm-via-read on busy timeout. |
| `SD_macca_diagnostic_v3.spin2` | (v3) v2 plus conditional sample-mode and align_delay retries on failing cells, sustained-load (32-write erase-block stress) and multi-block (CMD25/CMD18) phases. Insurance-grade single-session characterization. |
