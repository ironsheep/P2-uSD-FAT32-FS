# Card State — what we know about every card

**Generated** from `census_drawer35_260824.log` by `tools/build_card_state.sh`. **Do not hand-edit.**

**Driver `v1.8.0` · 35 cards · one measurement pass · read-only throughout.**

> *** EVERY FIGURE HERE COMES FROM ONE TRANSCRIPT ON ONE DRIVER VERSION. *** That is
> the property the older catalog lacks: its throughput table silently mixes two
> instruments under one heading, so its rows are not comparable to each other. This
> file is regenerated rather than maintained, so a wrong number here means a wrong
> transcript — there is no third place for an error to live.

**What this is NOT.** No throughput figures, because the census is read-only and
spends no rested write state. No claim that a card is *reliable* at high speed —
`yes` means CMD6 succeeded and a 32 KB read-only verify passed, which is a long way
from proven under write load.

## Headline

| | count |
|---|---:|
| **Negotiate high speed** (43_750 kHz) | **18** |
| **Clean decline** — asked, and the card said no | 9 |
| **Pre-2.0** — `SD_SPEC < 2`, so CMD6 does not exist and it was never asked | 3 |
| **Stage 4 — the card switched and OUR verify read failed** | **4** |
| Other failure | 1 |
| Recovery flush **saturated** (≥65_536, ~1.31 s on every mount) | 8 |
| **No card record yet** (name shows blank) | 0 |

*** THERE IS NO CARD-SIDE HIGH-SPEED FAILURE IN THIS DRAWER. *** Every failure is
stage 4 — the card was asked, said yes, switched, and then our 50 MHz verify read
failed. Across three silicon keys and two vendors they share one fingerprint,
`crc_hs = 2/3`. That is a driver signature, not a card property.

## The stage-4 group — our failure, wearing four card names

| Card | Silicon key | PSN | `crc_hs` |
|---|---|---|---|
| Lexar Silver Plus 128GB | `$AD_LX128_2.2` | `$300ED3B0` | **2/3** |
| Amazon Basics 64GB SDXC | `$AD_USD00_2.0` | `$35841E2E` | **2/3** |
| Lexar Silver Plus 128GB | `$AD_LX128_2.2` | `$300ED10C` | **2/3** |
| Lexar Blue MicroSD XC A2 128GB | `$C9_MSSD0_6.1` | `$34490F1E` | **2/3** |

## Every card

`HS`: **yes** = switched and verified · **stage4** = switched, our read failed ·
`decline` = **asked, and the card said no** · **`pre-2.0` = `SD_SPEC < 2`, so CMD6
does not exist on that card and it was never asked** · `stage1/2/3` = never got there.

*** `pre-2.0` AND `decline` ARE NOT THE SAME ANSWER. *** Both come back from the
driver as FALSE with `ERROR() == 0`, which is honest -- neither offers high speed
and nothing went wrong. But calling a 2010-era SD 1.x card a *decline* claims a
refusal that never happened: the command it supposedly refused post-dates it.
Split here from the SCR, which the census captures for every card.
`flush` = recovery-flush clocks; **`65536+` is censored**, the loop gave up.
`CRC std` is ranges A+B at 25 MHz; `CRC hs` is the high-speed attempt itself.

| Card | Silicon key | PSN | MDT | HS | err | flush | WP p/t | warn/caps | CRC std | CRC hs |
|---|---|---|---|---|---:|---|---|---|---|---|
| Lexar Silver Plus 128GB | `$AD_LX128_2.2` | `$300ED3B0` | 2026/2 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
| Amazon Basics 64GB SDXC | `$AD_USD00_2.0` | `$35841E2E` | 2025/7 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
| Gigastone "High Endurance" 8GB SDHC MLC | `$9F_00000_0.0` | `$0001B9D5` | 2021/9 | **yes** | 0 | 203 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Gigastone "High Endurance" 16GB SDHC MLC | `$00_SD16G_2.0` | `$000003FB` | 2025/2 | **yes** | 0 | 0 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Gigastone "Camera Plus" 64GB SDXC | `$12_ASTC_2.0` | `$00000F14` | 2023/6 | **yes** | 0 | 0 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Gigastone Camera Plus 32GB | `$74_00000_0.0` | `$000001C7` | 2023/7 | **yes** | 0 | 1195 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Gigastone 32GB SDHC | `$74_00000_0.0` | `$000001C9` | 2023/7 | **yes** | 0 | 846 | 0/0 | $00/$00 | 0/0 | 0/0 |
| SanDisk MAX Endurance 32GB SDHC | `$03_SH32G_8.0` | `$5BFECCD8` | 2025/8 | decline | 0 | **65536+** | 0/0 | $00/$02 | 0/0 | 0/0 |
| SanDisk Extreme 64GB SDXC | `$03_SN64G_8.6` | `$7E650771` | 2022/11 | decline | 0 | **65536+** | 0/0 | $00/$02 | 0/0 | 0/0 |
| Lexar Silver Plus 128GB | `$AD_LX128_2.2` | `$300ED10C` | 2026/2 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
| SanDisk Industrial 16GB SDHC | `$03_SA16G_8.0` | `$93E9C0A1` | 2025/11 | decline | 0 | 6266 | 0/0 | $00/$02 | 0/0 | 0/0 |
| Samsung EVO Select 128GB | `$1B_GD4QT_3.0` | `$4AC85F42` | 2018/5 | **yes** | 0 | 0 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Samsung EVO Select 128GB SDXC | `$1B_GD4QT_3.0` | `$C0305565` | 2018/5 | **yes** | 0 | 0 | 0/0 | $00/$00 | 0/0 | 0/0 |
| SanDisk Nintendo Switch 128GB SDXC | `$03_SN128_8.0` | `$F79E34F6` | 2019/12 | decline | 0 | **65536+** | 0/0 | $00/$02 | 0/0 | 0/0 |
| SanDisk Extreme PRO 64GB SDXC | `$03_AGGCE_8.0` | `$DD1C1144` | 2017/3 | decline | 0 | 3284 | 0/0 | $00/$02 | 0/0 | 0/0 |
| SanDisk Extreme PRO 128GB SDXC | `$03_AGGCF_8.0` | `$E05C352B` | 2017/7 | decline | 0 | 6378 | 0/0 | $00/$02 | 0/0 | 0/0 |
| PNY 16GB SDHC | `$27_SD16G_3.0` | `$01CD5CF5` | 2018/8 | **yes** | 0 | **65536+** | 0/0 | $00/$00 | 0/0 | 0/0 |
| PNY 16GB (Panasonic silicon) | `$01_SD16G_6.0` | `$DADBEF2C` | 2018/8 | **yes** | 0 | 5644 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Kingston 8GB SDHC | `$41_SD8GB_3.0` | `$43F65DC9` | 2015/4 | **yes** | 0 | 121 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Western Digital WD Purple QD101 64GB SDXC | `$03_WX64G_8.0` | `$EEBAD6C0` | 2024/3 | decline | 0 | **65536+** | 0/0 | $00/$02 | 0/0 | 0/0 |
| Samsung EVO Select 32GB | `$1B_GB1QT_3.0` | `$55976740` | 2020/3 | **yes** | 0 | 0 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Samsung PRO Endurance 128GB SDXC | `$1B_JD1Y7_3.0` | `$D27654A6` | 2025/12 | **yes** | 0 | 5574 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Maxell NCard 4GB | `$89_NCard_1.0` | `$0000058F` | 2010/8 | **yes** | 0 | **65536+** | 0/0 | $00/$00 | 0/0 | 0/0 |
| "Cloudisk" 2 GB SDSC (counterfeit twin of Lerdisk asdfg) | `$05_asdfg_2.2` | `$00001680` | 2025/11 | pre-2.0 | 0 | 1211 | 0/0 | $04/$00 | 0/0 | 0/0 |
| Lexar Red MicroSD XC A1 V30 U3 64GB **(RETIRED 2026-10-29)** | `$AD_MSSD0_6.1` | `$33549024` | 2024/11 | **yes** | 0 | 0 | 0/0 | $00/$00 | 0/0 | 0/0 |
| "Chinese Made" #1 8GB SDHC (claims SanDisk) | `$03_SU08G_8.0` | `$0AA81F11` | 2010/10 | decline | 0 | **65536+** | 0/0 | $00/$00 | 0/0 | 0/0 |
| "Chinese Made" #2 8GB SDHC (Samsung inside) | `$1B_00000_1.0` | `$D9FB539C` | 2014/8 | **yes** | 0 | **65536+** | 0/0 | $00/$00 | 0/0 | 0/0 |
| Silicon Power Elite MicroSD XC 64GB | `$9F_SPCC_0.7` | `$00940105` | 2025/7 | **yes** | 0 | 1933 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Cloudisk 2GB (counterfeit, 2nd unit) | `$05_asdfg_2.2` | `$00019B39` | 2025/11 | pre-2.0 | 0 | 2929 | 0/0 | $04/$00 | 0/0 | 0/0 |
| Samsung EVO 64GB (FAULTY) | `$00__0.0` | `$00000000` | 2000/0 | **stage1** | -7 | 0 | -1/-1 | $00/$00 | 0/0 | 0/0 |
| Sony SR-16UY 16GB SDHC (Taiwan) | `$27_SD16G_3.0` | `$DA00094B` | 2016/10 | **yes** | 0 | 0 | 0/0 | $00/$02 | 0/0 | 0/0 |
| SanDisk 8GB SDHC (Taiwan) | `$03_SS08G_3.0` | `$DAAEE8AD` | 2015/9 | **yes** | 0 | 2276 | 0/0 | $00/$00 | 0/0 | 0/0 |
| Lexar Blue MicroSD XC A2 128GB | `$C9_MSSD0_6.1` | `$34490F1E` | 2025/4 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
| "Lerdisk" 1 GB SDSC (counterfeit twin of Cloudisk asdfg) | `$05_asdfg_2.2` | `$000001F4` | 2025/12 | pre-2.0 | 0 | 4091 | 0/0 | $04/$00 | 0/0 | 0/0 |
| SanDisk Ultra 32GB | `$03_SL32G_8.0` | `$43694009` | 2016/11 | decline | 0 | 10793 | 0/0 | $00/$02 | 0/0 | 0/0 |

## Cards owing a record

These have full measured state above and no `DOCs/cards/*.md` file. **Every input a
record needs is now in the transcript** — including the raw CID/CSD/SCR dumps, which
were hand-transcribed before the census emitted them. **The one thing still missing
is the printed label, which no driver can read.**

| PSN | Silicon key | MDT | HS |
|---|---|---|---|

> **Hand-added 2026-11-16 (the generator has no retired-card or owed-row input, so a regeneration from
> the census log drops this block and the two markers on the Lexar Red lines; `tools/build_card_state.sh`
> needs them).**
>
> | PSN | Silicon key | MDT | Status |
> |---|---|---|---|
> | `$31899471` | `$AD_MSSD0_6.1` | 2024/11 | **Owes a census row.** The Lexar Red unit in service since 2026-10-29; it was not in the 2026-08-24 census. No register values are recorded here for it (its page states the CSD, OCR and SCR equal the retired unit's; the CID differs). |
> | `$33549024` | `$AD_MSSD0_6.1` | 2024/11 | **RETIRED 2026-10-29.** Unreadable (`initCardOnly()` error -1 in three powered identifies, nothing written to it). Its census row and raw registers below are historical. |

## Raw registers

Captured in the same seating as everything above, so a card record can be written
without re-seating the card.

### `$300ED3B0` — Lexar Silver Plus 128GB

```
CID: $AD $4C $53 $4C $58 $31 $32 $38 $22 $30 $0E $D3 $B0 $A1 $A2 $AD
CSD: $40 $0E $00 $32 $DB $79 $00 $03 $AE $07 $7F $80 $0A $40 $00 $27
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

### `$35841E2E` — Amazon Basics 64GB SDXC

```
CID: $AD $4C $53 $55 $53 $44 $30 $30 $20 $35 $84 $1E $2E $A1 $97 $27
CSD: $40 $0E $00 $32 $DB $79 $00 $01 $D7 $7B $7F $80 $0A $40 $00 $8B
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

### `$0001B9D5` — Gigastone "High Endurance" 8GB SDHC MLC

```
CID: $9F $54 $49 $30 $30 $30 $30 $30 $00 $00 $01 $B9 $D5 $01 $59 $93
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $3A $0D $7F $80 $0A $40 $00 $8D
SCR: $02 $B5 $80 $43 $00 $00 $00 $00
```

### `$000003FB` — Gigastone "High Endurance" 16GB SDHC MLC

```
CID: $00 $34 $32 $53 $44 $31 $36 $47 $20 $00 $00 $03 $FB $01 $92 $D5
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $77 $0B $7F $80 $0A $40 $00 $4F
SCR: $02 $B5 $80 $43 $00 $00 $00 $00
```

### `$00000F14` — Gigastone "Camera Plus" 64GB SDXC

```
CID: $12 $34 $56 $41 $53 $54 $43 $00 $20 $00 $00 $0F $14 $01 $76 $4D
CSD: $40 $0E $00 $32 $5B $59 $00 $01 $D1 $EB $7F $80 $0A $40 $00 $A1
SCR: $02 $C5 $84 $83 $00 $00 $00 $00
```

### `$000001C7` — Gigastone Camera Plus 32GB

```
CID: $74 $4A $60 $30 $30 $30 $30 $30 $00 $00 $00 $01 $C7 $01 $77 $0B
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $E8 $F5 $7F $80 $0A $40 $00 $D1
SCR: $02 $B5 $80 $83 $00 $00 $00 $00
```

### `$000001C9` — Gigastone 32GB SDHC

```
CID: $74 $4A $60 $30 $30 $30 $30 $30 $00 $00 $00 $01 $C9 $01 $77 $09
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $E8 $F5 $7F $80 $0A $40 $00 $D1
SCR: $02 $B5 $80 $83 $00 $00 $00 $00
```

### `$5BFECCD8` — SanDisk MAX Endurance 32GB SDHC

```
CID: $03 $53 $44 $53 $48 $33 $32 $47 $80 $5B $FE $CC $D8 $01 $98 $79
CSD: $40 $0E $00 $32 $DB $79 $00 $00 $ED $C8 $7F $80 $0A $40 $40 $E5
SCR: $02 $35 $84 $87 $00 $00 $00 $00
```

### `$7E650771` — SanDisk Extreme 64GB SDXC

```
CID: $03 $53 $44 $53 $4E $36 $34 $47 $86 $7E $65 $07 $71 $01 $6B $8D
CSD: $40 $0E $00 $32 $DB $79 $00 $01 $DB $D3 $7F $80 $0A $40 $40 $F9
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

### `$300ED10C` — Lexar Silver Plus 128GB

```
CID: $AD $4C $53 $4C $58 $31 $32 $38 $22 $30 $0E $D1 $0C $A1 $A2 $49
CSD: $40 $0E $00 $32 $DB $79 $00 $03 $AE $07 $7F $80 $0A $40 $00 $27
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

### `$93E9C0A1` — SanDisk Industrial 16GB SDHC

```
CID: $03 $53 $44 $53 $41 $31 $36 $47 $80 $93 $E9 $C0 $A1 $01 $9B $59
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $76 $B2 $7F $80 $0A $40 $40 $13
SCR: $02 $35 $84 $43 $00 $00 $00 $00
```

### `$4AC85F42` — Samsung EVO Select 128GB

```
CID: $1B $53 $4D $47 $44 $34 $51 $54 $30 $4A $C8 $5F $42 $01 $25 $B9
CSD: $40 $0E $00 $32 $5B $59 $00 $03 $B9 $FF $7F $80 $0A $40 $40 $AB
SCR: $02 $C5 $80 $03 $00 $00 $00 $00
```

### `$C0305565` — Samsung EVO Select 128GB SDXC

```
CID: $1B $53 $4D $47 $44 $34 $51 $54 $30 $C0 $30 $55 $65 $01 $25 $E9
CSD: $40 $0E $00 $32 $5B $59 $00 $03 $B9 $FF $7F $80 $0A $40 $40 $AB
SCR: $02 $C5 $80 $03 $00 $00 $00 $00
```

### `$F79E34F6` — SanDisk Nintendo Switch 128GB SDXC

```
CID: $03 $53 $44 $53 $4E $31 $32 $38 $80 $F7 $9E $34 $F6 $01 $3C $63
CSD: $40 $0E $00 $32 $DB $79 $00 $03 $B8 $AB $7F $80 $0A $40 $40 $5F
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

### `$DD1C1144` — SanDisk Extreme PRO 64GB SDXC

```
CID: $03 $53 $44 $41 $47 $47 $43 $45 $80 $DD $1C $11 $44 $01 $13 $55
CSD: $40 $0E $00 $32 $5B $59 $00 $01 $DB $D3 $7F $80 $0A $40 $40 $DF
SCR: $02 $45 $84 $43 $00 $00 $00 $00
```

### `$E05C352B` — SanDisk Extreme PRO 128GB SDXC

```
CID: $03 $53 $44 $41 $47 $47 $43 $46 $80 $E0 $5C $35 $2B $01 $17 $F9
CSD: $40 $0E $00 $32 $5B $59 $00 $03 $B8 $AB $7F $80 $0A $40 $40 $79
SCR: $02 $45 $84 $43 $00 $00 $00 $00
```

### `$01CD5CF5` — PNY 16GB SDHC

```
CID: $27 $50 $48 $53 $44 $31 $36 $47 $30 $01 $CD $5C $F5 $01 $28 $1F
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $74 $27 $7F $80 $0A $40 $00 $0F
SCR: $02 $35 $80 $00 $01 $00 $00 $00
```

### `$DADBEF2C` — PNY 16GB (Panasonic silicon)

```
CID: $01 $50 $41 $53 $44 $31 $36 $47 $60 $DA $DB $EF $2C $01 $28 $CB
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $73 $67 $7F $80 $0A $40 $00 $F1
SCR: $02 $05 $80 $80 $01 $00 $00 $00
```

### `$43F65DC9` — Kingston 8GB SDHC

```
CID: $41 $34 $32 $53 $44 $38 $47 $42 $30 $43 $F6 $5D $C9 $00 $F4 $A1
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $3A $8F $7F $80 $0A $40 $00 $87
SCR: $02 $B5 $80 $00 $00 $00 $00 $00
```

### `$EEBAD6C0` — Western Digital WD Purple QD101 64GB SDXC

```
CID: $03 $53 $44 $57 $58 $36 $34 $47 $80 $EE $BA $D6 $C0 $01 $83 $4B
CSD: $40 $0E $00 $32 $DB $79 $00 $01 $DB $D3 $7F $80 $0A $40 $40 $F9
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

### `$55976740` — Samsung EVO Select 32GB

```
CID: $1B $53 $4D $47 $42 $31 $51 $54 $30 $55 $97 $67 $40 $01 $43 $9D
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $EE $7F $7F $80 $0A $40 $40 $55
SCR: $02 $85 $84 $82 $00 $00 $00 $00
```

### `$D27654A6` — Samsung PRO Endurance 128GB SDXC

```
CID: $1B $53 $4D $4A $44 $31 $59 $37 $30 $D2 $76 $54 $A6 $A1 $9C $BD
CSD: $40 $0E $00 $32 $DB $79 $00 $03 $BA $FF $7F $80 $0A $40 $00 $2D
SCR: $02 $05 $84 $87 $00 $00 $00 $00
```

### `$0000058F` — Maxell NCard 4GB

```
CID: $89 $03 $02 $4E $43 $61 $72 $64 $10 $00 $00 $05 $8F $00 $A8 $39
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $1D $99 $7F $80 $0A $40 $00 $D3
SCR: $02 $35 $80 $00 $00 $00 $00 $00
```

### `$00001680` — "Cloudisk" 2 GB SDSC (counterfeit twin of Lerdisk asdfg)

```
CID: $05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $00 $16 $80 $01 $9B $00
CSD: $00 $0E $00 $32 $5B $5A $83 $BF $DD $FF $FF $9F $0A $80 $40 $00
SCR: $01 $85 $00 $00 $00 $00 $00 $00
```

### `$33549024` — Lexar Red MicroSD XC A1 V30 U3 64GB (RETIRED 2026-10-29)

```
CID: $AD $4C $53 $4D $53 $53 $44 $30 $61 $33 $54 $90 $24 $71 $8B $55
CSD: $40 $0E $00 $32 $DB $79 $00 $01 $D2 $67 $7F $80 $0A $40 $00 $59
SCR: $02 $45 $84 $87 $33 $33 $30 $39
```

### `$0AA81F11` — "Chinese Made" #1 8GB SDHC (claims SanDisk)

```
CID: $03 $53 $44 $53 $55 $30 $38 $47 $80 $0A $A8 $1F $11 $00 $AA $03
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $3B $37 $7F $80 $0A $40 $40 $AF
SCR: $02 $35 $80 $01 $00 $00 $00 $00
```

### `$D9FB539C` — "Chinese Made" #2 8GB SDHC (Samsung inside)

```
CID: $1B $53 $4D $30 $30 $30 $30 $30 $10 $D9 $FB $53 $9C $00 $E8 $B1
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $3A $CD $7F $80 $0A $40 $00 $97
SCR: $02 $35 $80 $03 $00 $00 $00 $00
```

### `$00940105` — Silicon Power Elite MicroSD XC 64GB

```
CID: $9F $54 $49 $53 $50 $43 $43 $20 $07 $00 $94 $01 $05 $71 $97 $6B
CSD: $40 $0E $00 $32 $DB $59 $00 $01 $CF $9B $7F $80 $0A $40 $00 $81
SCR: $02 $45 $84 $8F $33 $33 $30 $39
```

### `$00019B39` — Cloudisk 2GB (counterfeit, 2nd unit)

```
CID: $05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $01 $9B $39 $01 $9B $00
CSD: $00 $0E $00 $32 $5B $5A $83 $BF $DD $FF $FF $9F $0A $80 $40 $00
SCR: $01 $85 $00 $00 $00 $00 $00 $00
```

### `$00000000` — Samsung EVO 64GB (FAULTY)

```
CID: $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00
CSD: 
SCR: $00 $00 $00 $00 $00 $00 $00 $00
```

### `$DA00094B` — Sony SR-16UY 16GB SDHC (Taiwan)

```
CID: $27 $50 $48 $53 $44 $31 $36 $47 $30 $DA $00 $09 $4B $01 $0A $FF
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $77 $5F $7F $80 $0A $40 $00 $4B
SCR: $02 $35 $84 $02 $01 $00 $00 $00
```

### `$DAAEE8AD` — SanDisk 8GB SDHC (Taiwan)

```
CID: $03 $50 $54 $53 $53 $30 $38 $47 $30 $DA $AE $E8 $AD $00 $F9 $BB
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $39 $B7 $7F $80 $0A $40 $00 $3B
SCR: $02 $35 $80 $02 $01 $00 $00 $00
```

### `$34490F1E` — Lexar Blue MicroSD XC A2 128GB

```
CID: $C9 $4D $60 $4D $53 $53 $44 $30 $61 $34 $49 $0F $1E $A1 $94 $B1
CSD: $40 $0E $00 $32 $DB $79 $00 $03 $A8 $53 $7F $80 $0A $40 $00 $F3
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

### `$000001F4` — "Lerdisk" 1 GB SDSC (counterfeit twin of Cloudisk asdfg)

```
CID: $05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $00 $01 $F4 $01 $9C $00
CSD: $00 $0E $00 $32 $5B $59 $83 $BF $DD $FF $FF $BF $0A $40 $40 $00
SCR: $01 $85 $00 $00 $00 $00 $00 $00
```

### `$43694009` — SanDisk Ultra 32GB

```
CID: $03 $53 $44 $53 $4C $33 $32 $47 $80 $43 $69 $40 $09 $01 $0B $1D
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $ED $C8 $7F $80 $0A $40 $40 $C3
SCR: $02 $35 $80 $03 $00 $00 $00 $00
```

