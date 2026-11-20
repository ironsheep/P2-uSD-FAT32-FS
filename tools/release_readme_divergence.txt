# Deliberate divergences between a .release/ README and its repo twin.
# Format: pair|kind|token|side|reason   (side is src-only or release-only). Read the header of
# check_release_readme_pairs.sh. A record whose drift has gone is STALE and fails the check.
README.md|api|sd.createFileNew|src-only|repo Quick Start shows read then create-and-write; the release Quick Start shows a read loop with error reporting. Both are public methods of micro_sd_fat32_fs.spin2
README.md|api|sd.writeHandle|src-only|same: the repo Quick Start writes a file, the release Quick Start only reads
README.md|api|sd.error|release-only|the release Quick Start reports a mount failure with sd.error(); the repo Quick Start does not. error() is PUB ERROR() in micro_sd_fat32_fs.spin2
README.md|api|sd.handleError|release-only|the release Quick Start reports a failed read with sd.handleError(handle); the repo Quick Start does not. Public method of micro_sd_fat32_fs.spin2
README.md|doc|CARD-CATALOG.md|src-only|DOCs/cards/ is repo-only: release.yml copies nothing from DOCs/cards, so the link would dangle in the zip
README.md|doc|FAT32-API-CONCEPTS-REFERENCE.md|src-only|DOCs/Reference/ is repo-only: release.yml copies nothing from DOCs/Reference, so the link would dangle in the zip
README.md|spin2|SD_card_info_tests.spin2|src-only|diagnostic-tests/ is repo-only developer probes; release.yml does not copy it, and the release README has no such tree
README.md|spin2|SD_diag_fsck_window_test.spin2|src-only|diagnostic-tests/ is repo-only; not in release.yml's copy list
README.md|spin2|SD_freq_sweep_tests.spin2|src-only|diagnostic-tests/ is repo-only; not in release.yml's copy list
README.md|spin2|SD_spi_limit_test.spin2|src-only|diagnostic-tests/ is repo-only; not in release.yml's copy list
