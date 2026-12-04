| PSN | Silicon key | MDT | Status |
|---|---|---|---|
| `$31899471` | `$AD_MSSD0_6.1` | 2024/11 | **No August census row.** The Lexar Red unit in service since 2026-10-29; it was not in the 2026-08-24 census. It was read at the identity pass (position 25, 2026-11-29) and has a catalog-pass seating (`tools/logs/catalog/31899471/`); its row comes from those. Its page states the CSD, OCR and SCR equal the retired unit's; the CID differs. |
| `$33549024` | `$AD_MSSD0_6.1` | 2024/11 | **RETIRED 2026-10-29.** Unreadable (`initCardOnly()` error -1 in three powered identifies, nothing written to it). Its census row and raw registers are historical. |
| `$00001680` | `$05_asdfg_2.2` | 2025/11 | **Position 24.** Did not initialise at the identity pass (2026-11-29). Read fully on the bench module on 2026-12-01 (`tools/logs/SD_card_identify_261201-162740.log`). |
| `$00940105` | `$9F_SPCC_0.7` | 2025/7 | **Position 28.** Did not initialise at the identity pass (2026-11-29). Read fully on the bench module on 2026-12-01 (`tools/logs/SD_card_identify_261201-162528.log`). |
| `$00000000` | — | — | **Position 26, the Samsung EVO 64GB.** Dead on every host (no CID; no reply on a Mac card reader 2026-11-30). Left the holder 2026-12-03; position 26 now holds a PNY 64 GB Elite. |
| `$0000058F` | `$89_NCard_1.0` | 2010/8 | **Position 23, the Maxell NCard 4GB.** Its format recheck at bench crossing 177 (2026-12-01) failed at the first write. Left the holder 2026-12-03; position 23 now holds a PNY 32 GB Elite. |
