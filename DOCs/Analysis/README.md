# Analysis

Analyses of predecessor drivers and of multi-cog interface design, and this
project's own analysis documents. The OB4269 documents analyse a predecessor
driver. The multi-cog pattern document is historical: it records the earlier
shared-mailbox design this driver has since replaced.

## Contents

| Document | Description |
|----------|-------------|
| [MULTI-COG-INTERFACE-PATTERN.md](MULTI-COG-INTERFACE-PATTERN.md) | Historical: the earlier shared-mailbox multi-cog pattern (the current design is in `SD-CARD-DRIVER-THEORY.md`) |
| [OB4269-FAT32-COMPLIANCE-ANALYSIS.md](OB4269-FAT32-COMPLIANCE-ANALYSIS.md) | OB4269 FAT32 driver specification compliance analysis |
| [OB4269-PERFORMANCE-STUDY.md](OB4269-PERFORMANCE-STUDY.md) | OB4269 FAT32 driver performance study |

## Where the driver's own findings are

What a driver user needs from this driver's investigations is written into the
documents that describe the driver as it stands:

| Topic | Where |
|-------|-------|
| Card/bus behaviour (CMD12 read-ahead race, R1 framing, SPI clock quantization, bus sharing, where the driver departs from the SD spec) | [SD-CARD-DRIVER-THEORY.md](../SD-CARD-DRIVER-THEORY.md) |
| Error contract, write-error semantics, what a pulled card loses | [ERROR-HANDLING-GUIDE.md](../ERROR-HANDLING-GUIDE.md) |
| Counterfeit, dummy-CRC and fake-capacity cards | [COUNTERFEIT-CARDS.md](../cards/COUNTERFEIT-CARDS.md) |
| Why the driver made a given design choice | [TECHNICAL-DECISIONS.md](../Decisions/TECHNICAL-DECISIONS.md) |
| How the audit judges benign filesystem inconsistencies | [SD-FAT32-AUDIT-THEORY.md](../Utils/SD-FAT32-AUDIT-THEORY.md) |
| Hardware case studies | [../Research/](../Research/) |
