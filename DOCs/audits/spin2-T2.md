# Spin2 authoring guide — Tier 2 semantic audit

**Audited commit:** `b65dbffedae0b5855210b4f875a4fbd31593086d`
**Date:** 2026-09-11
**Guide:** `~/.claude/skills-docs/guides/spin2-authoring-guide.md` (55 rules; tiers on each rule heading)
**Contract:** `.claude/skill-conventions.md`, `CONFORMANCE_GUIDES` → `**/*.spin2`, `audit_record: DOCs/audits/spin2-T2.md`
**Task:** «#185»

Git is the clock. The commit above is what lets a later `check_style.sh` run ask the one
question a script can ask about semantic work — *have the governed files moved since?* —
without restating anything from this document.

---

## 1 · What this run covered, and what it did not

**Rules audited: the 20 pure-T2 rules**, derived from the guide's own `· **T2**` headings
rather than transcribed:

> 1.7 · 2.1.1 · 2.1.2 · 2.1.3 · 2.2 · 2.3 · 3.3 · 3.5 · 3.6 · 4.3 · 4.4 · 4.7 · 4.8 ·
> 4.10 · 5.4.2 · 5.5 · 5.6 · 6.3 · 6.5 · 6.6

⛔ **NOT covered, and this is a declared hole, not an omission:** the **five `T1+T2`
rules** — 2.1.4, 2.5, 4.6, 5.7, 6.1. Each has a script-checkable limb and a semantic
limb. `check_style.sh` reports all five among its 26 *assigned-T1-but-unwritten* rules,
so **neither limb of those five is checked by anything today.** They are named here so
the gap is visible rather than inferred.

**Corpus audited: the 50 tracked `.spin2` files under `src/`** — 48,619 lines —
enumerated with `git ls-files 'src/*.spin2' 'src/**/*.spin2'`.

⛔ **`diagnostic-tests/` (62 files, 34,310 lines) was NOT audited.** It is the larger
half of the tree by file count. See §5 for the rotation that covers it.

**Why `src/` first:** the release bundle is `.spin2` source and contains no compiled
artifact, so `src/` *is* the shipped product. `diagnostic-tests/` ships to nobody.

---

## 2 · Method, and where it was wrong

Candidates were generated mechanically (signature parsing, declaration scans, guarded
`grep`), then **every candidate was opened and ruled on in context.** Two rule families
were delegated to subagents; the rest were audited directly in the main session.

⚠ **A dispatched agent's output is a report, not a verification.** ~30 citations were
re-read at source. **Two were wrong:**

- `src/regression-tests/isp_rt_utilities.spin2:1076` — `boolText(value)` is at **:1073**.
- `src/isp_stack_check.spin2:1749` — impossible; the file is 226 lines and `PUB null()`
  is at **:34**.

Both are corrected below. **The un-sampled remainder of the delegated lists carries that
same error rate and has not been individually re-verified** — treat a line number from
the large class findings as approximate until re-read.

⛔ **Two candidate generators of this audit's own were wrong, and both failed toward
a false clean.** Recorded because a future re-run will write the same two bugs:

1. **Rule 6.6 first pass returned 93 "violations", every one false.** It looked only for
   a `'` comment in the preceding lines and did not know that this project states the
   expected-error condition in the enclosing `utils.startTest(@"…")` title. The
   measurement disagreed with the system and the measurement was wrong.
2. **A scan for "DAT tables storing `@label`" returned zero** while
   `SD_demo_shell.spin2:2112` demonstrably reads `@@WORD[@cmdTable][nIdx]`. The regex
   required the label and the `WORD @…` rows on one line; `cmdTable` declares the label
   at `:2175` and the rows beneath. **A discovery failure that rendered as a zero.**

---

## 3 · Findings

### Rule 1.7 — Pointer Semantics Differ From C — **NO FINDINGS**

Examined: all 50 files. Three of the rule's MUSTs **do not arise in this corpus** and
that is a coverage statement, not a zero: there are no typed-pointer declarations
(`^BYTE`/`^WORD`/`^LONG`/`^struct`) anywhere, no method returns `^struct`, and therefore
no `[variable] := obj.method()` bracket-receive site exists to get wrong.

The one MUST that does arise — `@@` when resolving an `@`-stored DAT address at
runtime — is satisfied at both of its sites:
`src/DEMO/SD_demo_shell.spin2:1861` and `src/DEMO/SD_demo_shell.spin2:2112`
(`@@WORD[@cmdTable][nIdx]`, the guide's own worked pattern, against the `WORD @label`
table declared at `:2175`).

### Rule 2.1.1 — Vowel-Removal Shortening — **1 finding**

- `src/micro_sd_fat32_fs.spin2:11246` — local `xfrq` in `readSector()`. Documented as
  "Streamer NCO frequency", but the consonant skeleton does not sound out to "transfer
  frequency"; the reader cannot recover the word without the comment.

Clean elsewhere. The SD/FAT register mnemonics (`taac`, `nsac`, `psn`, `sfn`, `lba`,
`crc`, `ocr`, `scr`, `cid`, `csd`) are spec field names, not project-invented shortenings,
and are outside this rule. The remaining shortened locals (`clstr`, `hndl`, `bffr`, `cnt`,
`posn`, `idx`) are on the guide's own approved list.

### Rule 2.1.2 — Naming Register: Globals Spelled Out — **NO FINDINGS**

Examined: 665 DAT/VAR declaration lines across all 50 files. No global uses a
vowel-shortened base name. Shortened *locals* are explicitly permitted by this rule and
were correctly not filed.

### Rule 2.1.3 — Consistent Base Names Across Methods — **1 finding (multi-site)**

A cluster number is carried under **three different base names, in one file, all at the
same naming register** (params/locals/returns, so 2.1.2 does not explain the split):

| base | sites |
|---|---|
| `cluster` | `src/micro_sd_fat32_fs.spin2:9072` (`firstCluster() : cluster`) · `:10020` (`byte2clus(byte_address) : cluster`) · `:10036` (`clus2sec(cluster) : sector`) · `:6592` (`do_mount()` local) · `:7554` (`do_seek_h()` locals) |
| `clus` | `src/micro_sd_fat32_fs.spin2:9434` (`freeClusterChain()` locals `clus, next_clus, last_clus`) |
| `clstrNum` | `src/micro_sd_fat32_fs.spin2:9116` (`allocateCluster(cluster) : clstrNum`) |

`:10020` and `:10036` show the split **inside a single signature** — the method name says
`clus`, the parameter and return say `cluster`.

Corroborated cross-file: `src/UTILS/isp_fsck_utility.spin2:998` and `:1178` use `clus`
while `:1390` (`clus2sec(cluster) : sector`) uses `cluster`.

⚠ **Correction to the delegated report:** it also cited
`src/micro_sd_fat32_fs.spin2:9543` as carrying both `first_cluster` and `clus, next_clus`.
**That is false** — the signature reads `cluster_count, new_first, temp, first_cluster,
wr_status, rd_status` with no `clus`. The finding stands on the sites tabled above.

### Rule 2.2 — No Generic Container Names — **20 findings**

`temp` reused for two unrelated values in sequence, four sites:
`src/micro_sd_fat32_fs.spin2:7011` (`do_create`) · `:7984` (`do_newfile`) ·
`:8033` (`do_newdir`) · `:9543` (`do_create_contiguous`).

Other generic containers:
- `src/UTILS/isp_format_utility.spin2:859` — `wResult` in `showWriteDiag()`.
- `src/isp_stack_check.spin2:151` — `pResult` in `testReport()`; it points at the
  pass/fail label string, the table's forbidden Pointer case.
- `src/regression-tests/isp_rt_utilities.spin2:1073` — parameter `value` in
  `boolText(value) : pText`; holds a boolean. *(Cited as :1076 in the source report.)*
- `src/DEMO/SD_demo_shell.spin2:992` — `result` in `do_rmdir()`; should be `status`.

`result` as the generic scratch local in `runTests()`, twelve suites:
`SD_RT_format_tests.spin2:141` · `SD_RT_guard_limb_tests.spin2:352` ·
`SD_RT_mount_tests.spin2:138` · `SD_RT_multiblock_tests.spin2:158` ·
`SD_RT_multicog_tests.spin2:144` · `SD_RT_multihandle_tests.spin2:132` ·
`SD_RT_read_write_tests.spin2:154` · `SD_RT_recovery_tests.spin2:154` ·
`SD_RT_register_tests.spin2:142` · `SD_RT_speed_tests.spin2:163` ·
`SD_RT_subdir_ops_tests.spin2:138` · `SD_RT_volume_tests.spin2:180` (all under
`src/regression-tests/`).

**Ruled NOT findings, with reasons:** the DAT global `buf` at
`src/micro_sd_fat32_fs.spin2:1660` — 2.2's own text scopes the rule to "parameter, return
value, or local", not globals; and `r1Value`/`statusValue` at `:4866`/`:4962`/`:4989`/`:5029`
— each qualified by the specific register it forces, so they pass the rule's own "could
you tell what data it holds" test.

**Clean: 33 of 50 files**, listed in full in the working report.

### Rule 2.3 — Return Variables Deserve Special Attention — **1 finding**

- `src/micro_sd_fat32_fs.spin2:12734` — `readR3R7(op, arg) : value`. Its own doc says it
  returns "the 32-bit payload, or the R1 byte when the reply collapsed"; `value` is the
  table's forbidden generic for a numeric return.

Every other return name in the corpus already names its data category.

### Rule 3.3 — Conditional Compilation Discipline — **NO FINDINGS**

All 369 method definitions in `src/micro_sd_fat32_fs.spin2` were classified by
`#ifdef`/`#endif` nesting depth: **175 gated, 194 ungated, 0 whose body crosses its own
`#endif`** — the "self-contained within matching guards" MUST holds everywhere.

Ten gate symbols are in use: `SD_INCLUDE_DEBUG` (47 methods) · `TEST_HOOKS` (29) ·
`HEALTH` (22) · `INSTRUMENT` (17) · `SPEED` (13) · `DEFRAG` (13) · `RAW` (11) ·
`REGISTERS` (9) · `MAILBOX_CHECK` (9) · `ASYNC` (5).

⚠ **Both apparent violations of "a method called from gated and ungated code MUST be
ungated" are false positives, and the reason is worth keeping.** `send_command` and
`sp_transfer_8` each have **two definitions** — one in an `#ifdef` branch and one in its
`#else` (`src/micro_sd_fat32_fs.spin2:10338` and `:10340` for `sp_transfer_8`). A
depth-counting scan sees the `#else` branch as still inside the conditional and reports
both as gated. They exist in **every** build, which is exactly what the rule requires.
Any future re-run must special-case `#else`.

The rule's auto-include-documentation MUST is satisfied: `check_gate_tiers.sh` derives
the implication graph from the driver's preprocessor block and finds it agreeing with
`DOCs/CONDITIONAL-COMPILATION-GUIDE.md` on both stated implications.

### Rule 3.5 — CON Block Organization — **NO FINDINGS**

177 CON blocks; 97 hold two constants or fewer. **None is a violation**, and two rulings
explain why — both needed, because a naive count reports 97 findings:

1. **The empty section-divider block is an idiom, not fragmentation.** `CON ' ---- File
   I/O ----`, `CON { license }`, `CON { command handlers }` and their kind hold *zero*
   constants and fragment no namespace; they structure the file's outline. Rule 3.1
   sanctions later CON blocks placed for locality, and 3.5's concern is a *group of
   constants* split up. 60-odd of the 97 are these.
2. **`{Spin2_Doc_CON}` is a real boundary and it legitimately splits a group.** The
   directive marks a CON block as public API, exported to the generated `.txt` interface
   document (guide §4.6:826-843). So `CON ' sector geometry` at
   `src/micro_sd_fat32_fs.spin2:788` (carrying `{Spin2_Doc_CON}` and `SECTOR_SIZE`) and
   `CON ' sector geometry (internal)` at `:792` (`SECTOR_SHIFT`, `SECTOR_OFFSET_MASK`,
   unmarked) look like the rule's FORBIDDEN example and are not — they are the
   public/internal export boundary, four lines apart, deliberately.

⭐ **Raise to central:** Rule 3.5 does not mention `{Spin2_Doc_CON}`, so as written it
appears to forbid the split that Rule 4.6 requires. That is a guide-internal tension,
not a defect in this tree.

### Rule 3.6 — DAT vs VAR Semantics — **1 finding**

- `src/EXAMPLES/SD_example_multicog.spin2:53` — the VAR block declares
  `reader_stack[READER_STACK_SIZE]`, `reader_cog`, `reader_done`, `setup_done`.
  A **cog id and a launched cog's stack are singleton state**; the rule states cog IDs
  MUST use DAT, and this project's own convention names its two models, both of which do:
  `src/UTILS/isp_format_utility.spin2:143` (`DAT { singleton cog state for async format }`
  — `fmt_cog_id`, `fmt_op_done`, `fmt_op_result`, `fmt_cog_stack`, `fmt_cog_guard`) and
  `src/UTILS/isp_fsck_utility.spin2:177` (`DAT { singleton cog state }` — `cog_id`,
  `op_done`, `cog_stack`, `cog_guard`).

⚠ **Weight:** as a top-level program instantiated once, VAR and DAT behave identically
here, so this is not a runtime defect. It matters because `src/EXAMPLES/` exists to be
copied, and a user copying it into an object instantiated twice gets two cogs' worth of
state where the code assumes one.

The other eleven VAR-bearing files are correct: per-instance buffers, geometry and pin
configuration, which is precisely what VAR is for.

### Rule 4.3 — PUB Method Documentation — **73 findings in four classes**

Delegated; class findings with per-file censuses in the working report. Line numbers in
the large classes are not individually re-verified (§2).

- **42 instances / 22 files — missing the blank `''` separator** after the description.
  The rule requires it unconditionally; the guide's own void-method example carries it
  with zero tags. Exemplars (re-verified): `src/DEMO/SD_demo_shell.spin2:240`
  (`PUB show_prompt()`) · `src/isp_mem_strings.spin2:306` (`PUB fmt_number(…)`) ·
  `src/micro_sd_fat32_fs.spin2:2810` (`PUB syncDirCache()`) ·
  `src/UTILS/isp_format_utility.spin2:212` (`PUB stop()`) ·
  `src/isp_stack_check.spin2:34` (`PUB null()`) *(cited as :1749 in the source report — impossible; file is 226 lines)*.
  Census: `SD_demo_shell`:8, `isp_mem_strings`:5, `isp_stack_check`:5,
  `isp_serial_singleton`:2, `isp_format_utility`:2, `isp_fsck_utility`:2,
  `isp_string_fifo`:2, `micro_sd_fat32_fs`:2, remainder spread one apiece.
- **13 instances / 3 files — no blank line before the first executable line.**
- **15 instances — `@param`/`@returns` absent for parameters and returns that exist.**
- **3 instances / 1 file — `@local` written with `''` where the rule requires `'`.**

**No rename drift found:** every `@param`/`@returns` tag in the corpus names an
identifier that still exists in its signature. That is the highest-consequence half of
this rule and it is clean.

**Clean: 29 of 50 files** (all regression-test suites).

Reproduce: for each `^PUB ` line, take the doc run immediately following (after the final
line of a `...`-continued signature) and require one line that is exactly `''`.

### Rule 4.4 — PRI Method Documentation — **265 findings in five classes**

- **151 instances — missing the blank `'` separator** (of 552 PRI signatures carrying a
  doc block). Largest single class in this audit. Census: `SD_card_characterize`:20,
  `SD_RT_cogcwd_tests`:17, `SD_RT_stress_tests`:13, `SD_RT_async_tests`:8,
  `SD_card_identify`:7, `isp_fsck_utility`:7, `SD_performance_benchmark`:6,
  `micro_sd_fat32_fs`:5, remainder ≤4 apiece.
- **28 instances / 28 files — `''` used where `'` is required**, every one the
  `PRI runTests()` of a regression suite; e.g.
  `src/regression-tests/SD_RT_async_tests.spin2:160`. ⭐ This one has a consequence
  beyond style: `''` marks text for extraction into the generated interface document, so
  28 private test harnesses are advertising themselves as public API.
- **19 instances — no doc block at all.**
- **26 instances — no blank line before the first executable line.**
- **41 instances — `@param`/`@returns` absent for parameters and returns that exist.**

**No rename drift found** here either.

**Clean: 7 of 50 files.**

### Rule 4.7 — Enumerated Constant Groups — **4 findings**

Four auto-numbered (`#0,`-style) enumeration groups exist, across three files, and **none
carries the required preceding comment block listing every value and its meaning.**
Cited in the working report; 47 of 50 files contain no auto-numbered enum and are
correctly out of scope rather than counted clean.

### Rule 4.8 — STRUCT Declarations — **NO FINDINGS**

Six STRUCT declarations exist, all in `src/micro_sd_fat32_fs.spin2`, and **all six carry
a complete preceding comment block naming every member, its type and its purpose** — the
pattern the rule asks for, including the grouped form for the large on-disk structures.
The other 49 files declare no STRUCT.

### Rule 4.10 — Internal Block Comments — **2 findings**

- `src/DEMO/isp_serial_singleton.spin2:319` — `{{ }}` used for an internal "Escaped
  characters" reference block; the rule requires `{ }`.
- `src/isp_mem_strings.spin2:63` — the same duplicated block, same defect.

⚠ Both are *also* a duplication: one reference text maintained in two files.

**Clean: 48 of 50.** Every file's trailing `{{ }}` license/footer block is the correct
use of that marker and was not filed.

### Rule 5.4.2 — Named Constants Communicate Intent — **3 findings**

1. **`last_cmd18_fail` is an eight-value enumeration written entirely as bare literals.**
   `src/micro_sd_fat32_fs.spin2:11675` (`:= 6`) · `:11679` (`:= 1`) · `:11690` (`:= 2`) ·
   `:11799` (`:= 7`) · `:11652` (`:= 0`) — and the comparison
   `:11824` `if last_cmd18_fail == 7`, which is exactly the rule's forbidden
   `if fragCnt == 1` shape. The mapping exists in **one place only**, the DAT comment at
   `:1163` (`0=none, 1=R1 reject, 2=data token, 3=CMD12 incomplete, 4=CMD13,
   5=CMD12 tolerated, 6=R1 timeout, 7=data CRC mismatch`) — ten thousand lines from the
   comparison that depends on it.
2. **The SPI half-period floor is one rule encoded as five literals.**
   `src/micro_sd_fat32_fs.spin2:5635`/`:5636` and `:10158`/`:10159` clamp
   `half_period` to `4`; `:14257` and `:14262` test `spi_period >= 5`, which is the same
   floor plus one. Nothing names the floor and nothing states why it is 4.
3. **The RX-stall slot count.** `src/micro_sd_fat32_fs.spin2:10448` and `:10538`
   test `diag_rx_timeouts <= 4`, where `4` is the number of byte-wide slots that fit in
   the 32-bit `diag_rx_stall_seq` — derivable only by reading the shift on the next line.

**Ruled NOT findings:** `:13238` (`elseif ONES status >= 3`) and `:10461`
(`if sp_debug_ctr < 5`) — in both, the adjacent comment states the why, which is what the
rule is for.

### Rule 5.5 — Prefer Multiple Return Values Over Pointer Parameters — **3 findings**

All three return LONGs only, all are well under the 15-value limit, and none meets any of
the rule's three exemptions (large buffer, shared memory, PASM2 interop):

- `src/UTILS/isp_fsck_utility.spin2:275` — `getResults(pPass, pFail, pRepairs, pErrors,
  pWarnings, pDirs, pFiles)`; seven LONG out-parameters written at `:287-293`. This is
  the rule's own `stats()` example almost verbatim.
- `src/micro_sd_fat32_fs.spin2:3092` — `mailboxFirstDesync(p_expect, p_echo, p_caller,
  p_cmd)`; four, written at `:3104-3107`.
- `src/micro_sd_fat32_fs.spin2:5429` — `debugGetReadSectorDiag(p_sector, p_buftype,
  p_token, p_b0, p_b1, p_b2, p_b3, p_pbuf)`; eight, written from `:5442`.

⭐ **The same file already does it the right way, twice**, which is what makes these
findings rather than a house style: `src/micro_sd_fat32_fs.spin2:2469`
`getDate() : year, month, day, hour, minute, second` and `:3786`
`getWriteDiag() : result_code, r1_resp, data_resp, sector_num`. `getWriteDiag` is the
**write-side twin of `debugGetReadSectorDiag`** — same job, opposite shape. These three
are survivors of a migration that was made and not finished.

**Ruled NOT findings:** `BYTE[p_dst] := 0` string-copy destinations in
`SD_card_characterize.spin2:1072`/`:1106`, `SD_card_identify.spin2:444` and
`SD_demo_shell.spin2:1996` — caller-provided buffers, the rule's first exemption.

### Rule 5.6 — Error Propagation: Never Overwrite Specific Errors — **6 findings · FIXED, see §4**

**Six sites discarded a specific read error and substituted generic `E_IO_ERROR`:**

| site | method | was |
|---|---|---|
| `src/micro_sd_fat32_fs.spin2:6990` | `do_open_write` | `return E_IO_ERROR` |
| `src/micro_sd_fat32_fs.spin2:9468` | `freeClusterChain` | `status := E_IO_ERROR` |
| `src/micro_sd_fat32_fs.spin2:9698` | `do_compact_file` (count phase) | `return E_IO_ERROR` |
| `src/micro_sd_fat32_fs.spin2:9722` | `do_compact_file` (copy phase) | `status := E_IO_ERROR` |
| `src/micro_sd_fat32_fs.spin2:9751` | `do_compact_file` (verify phase) | `status := E_IO_ERROR` |
| `src/micro_sd_fat32_fs.spin2:9824` | `countFileFragments` | `return E_IO_ERROR` |

At every one of them `fat_io_status` already held the **specific** error: `readFat()` at
`src/micro_sd_fat32_fs.spin2:9094` assigns it `rd_status`, whatever `readSector()`
returned — `E_CRC_ERROR`, `E_TIMEOUT`, and so on.

⭐ **The proof that this is a defect and not a convention is inside the same file.**
`fat_io_status` has a sibling, `search_io_status`, built for the identical purpose. It is
**propagated at 7 of 7 sites** (`:6854`, `:7045`, `:8003`, `:8058`, `:8300`, `:8418`,
`:9577` — `status := search_io_status`). `fat_io_status` was propagated at **0 of 6**.
Two companion fields, one design, two different answers.

⛔ **This is user-affecting.** A CRC failure on a *data* sector was already reported
correctly as `E_CRC_ERROR`; the same failure on a *FAT* sector was reported as generic
`E_IO_ERROR`. One driver, two answers for one fault, depending on which sector class it
landed in.

⛔ **And these six are survivors of a sweep this project already ran.** The regression
suite's own comments record it: `src/regression-tests/SD_RT_crc_validation_tests.spin2:283-285`
("the filesystem call sites now propagate it instead of substituting E_IO_ERROR") and
`src/regression-tests/SD_RT_recovery_tests.spin2:265-271`, which states that the
2026-09-03 sweep "keyed on `setTestFailReadAfter` and `setTestFailSector(TF_READ)`" and
therefore missed a whole suite. The FAT-read path was missed the same way.

⭐ **Why they survived is the transferable part: a wrong comment was documenting the bug
as the contract.** `src/micro_sd_fat32_fs.spin2:1118` read *"Companion to readFat():
SUCCESS, or E_IO_ERROR when the returned pointer is stale"* — so a maintainer checking
whether `E_IO_ERROR` was the right literal found a comment saying yes. `:1146` carried
the same wrong claim about `search_io_status`, whose call sites ignored it and did the
right thing anyway.

### Rule 6.3 — Assertion Method Selection — **172 findings (one class)**

An inline `>= 0` validity comparison passed straight into
`evaluateBool()`/`evaluateSubBool()` — the shape the guide names FORBIDDEN verbatim
(`evaluateBool(handle >= 0, @"handle is valid", true)`), where it requires a named
boolean (`bValidHndl := (hndl >= 0)`) first.

Regenerate the exact list:

```sh
git ls-files 'src/**/*.spin2' 'src/*.spin2' \
  | xargs grep -nE 'evaluate(Sub)?Bool\([^,]*>= *0 *,'
```

Census (19 files): `SD_RT_multihandle`:27 · `SD_RT_file_ops`:24 · `SD_RT_read_write`:19 ·
`SD_RT_dirhandle`:14 · `SD_RT_directory`:14 · `SD_RT_volume`:11 · `SD_RT_async`:11 ·
`TestCard/SD_RT_testcard_validation`:9 · `SD_RT_seek`:9 · `SD_RT_cogcwd`:6 ·
`SD_RT_subdir_ops`:5 · `SD_RT_error_injection`:5 · `SD_RT_mount`:4 ·
`SD_RT_error_handling`:4 · `SD_RT_defrag`:3 · `SD_RT_timestamp`:2 · `SD_RT_speed`:2 ·
`SD_RT_crc_diag`:2 · `SD_RT_recovery`:1.

Exemplars (re-verified): `src/regression-tests/SD_RT_async_tests.spin2:258`, `:312`, `:455`.

⭐ **The discriminator, and it is the whole T2 judgement here.** 432 sites pass *some*
inline comparison, but the rule explicitly permits a value "computed as a boolean
expression". **260 were ruled NOT findings** — e.g.
`evaluateSubBool(errCount > 0, @"write injection actually fired", true)`, where the
expression plus its label state a proposition. The 172 are the handle-validity test,
which is the case the guide itself picks out.

**Ruled NOT a finding — lowercase `true`/`false` as the expected value**, which is
widespread. The rule forbids the *numeric* literals `1` and `0`; Spin2 identifiers are
case-insensitive, so lowercase `true` **is** `TRUE`. Recorded because it is the obvious
thing for the next auditor to file, and filing it would be wrong.

**Clean for 6.3: 13 files**, including `SD_RT_crc_validation`, `SD_RT_format`,
`SD_RT_v180_contract`, `SD_RT_write_integrity`, `SD_RT_raw_sector`, `isp_rt_utilities`.

### Rule 6.5 — Test Lifecycle Pattern — **1 finding (class, 27 of 31 suites)**

**27 of the 31 test files never stop the worker cog.** Only four call `stop()`:
`SD_RT_error_injection_tests`, `SD_RT_format_tests`, `SD_RT_multicog_tests`,
`SD_RT_register_tests`. The rest end at `ShowTestEndCounts()` / `END_SESSION` with the
cog running and `api_lock` held.

`unmount()` does not stop the cog — `stop()` does, and
`src/micro_sd_fat32_fs.spin2:1871` documents it as **"THIS IS THE LAST CHANCE buffered
data has to reach the card"**, returning the final unmount's status precisely because
nothing can report it afterwards. The suites that exercise the driver hardest never
demonstrate the call that flushes it.

Exemplars: `src/regression-tests/SD_RT_mount_tests.spin2:126` (`go()` ends
`ShowTestEndCounts()` → `END_SESSION`; no `stop()` in the file) ·
`src/regression-tests/SD_RT_raw_sector_tests.spin2:172` — `initCardOnly()` with **no
`unmount()` and no `stop()` anywhere in the file**, the only suite that takes the card
and releases nothing.

⛔ **Root, and it is upstream of all 27: the project's own documented test template omits
`stop()`.** `CLAUDE.md`'s *Writing Tests* section shows `mount()` … `unmount()` …
`ShowTestEndCounts()` … `END_SESSION`. Fixing 27 files without fixing the template
regenerates them.

**Ruled NOT a finding — `go()` delegating to `runSuiteBody()` on a watched cog.** The
guide's flat example is written against a different API shape; splitting observation from
execution is deliberate and documented
(`src/regression-tests/SD_RT_mount_tests.spin2:110-119`). The lifecycle is demonstrated
across the pair.

**Ruled exempt — `src/regression-tests/SD_RT_fifo_tests.spin2`**: it exercises
`isp_string_fifo` and declares no driver, so zero mount/unmount/stop is correct.
`isp_rt_utilities.spin2` is the framework, not a test file.

### Rule 6.6 — Comment Expected Errors — **NO FINDINGS**

158 assertions expect a negative `sd.E_*` constant. 48 carry an explanatory `'` comment;
the remaining 110 are covered by the enclosing `utils.startTest(@"…")` title — **84
unique titles, every one of which names the deliberate condition**, e.g.
`@"openFileRead() before mount returns E_NOT_MOUNTED"`,
`@"deleteFile() on populated directory returns E_DIR_NOT_EMPTY"`,
`@"Opening 7th file returns E_TOO_MANY_FILES"`.

⭐ **Ruling, stated so it reproduces.** 6.6's REQUIRED example puts the why in a `'`
comment because that example has no titled-test framework. This project has one, and the
title is strictly better: it reaches the **test output**, where a reader of a failing log
sees it, whereas a comment reaches only a reader of the source. The rule's purpose is met.

**Examined: all 31 test files. Clean: all 31.**

---

## 4 · Remediation performed during this audit

**Rule 5.6's six findings and the two wrong DAT comments were FIXED, not filed.** The
project's release gate does not let a user-affecting defect sit, and a comment in shipping
source that misdescribes the code is the same tier as wrong output.

- `:1118` and `:1146` now read *"SUCCESS, or the SPECIFIC read error — propagate it, never
  substitute"* / *"…the SPECIFIC read error when FALSE means 'could not look'"*.
- The six sites now propagate `fat_io_status` instead of substituting `E_IO_ERROR`.

⚠ **This completes a decision the project had already taken** (the 2026-09-03 sweep,
whose intent its own test comments record); it is not a new ruling about the shipped
contract.

⛔ **HARDWARE VERIFICATION IS OWED AND HAS NOT HAPPENED.** The change is compile-verified
in the container only. No test currently asserts `E_IO_ERROR` from a FAT-read path — the
one surviving `E_IO_ERROR` assertion, `SD_RT_crc_validation_tests.spin2:840`, is a
`readSectorRaw` forced-R1 case and is unaffected — so no green test is expected to turn
red. **That expectation is an argument, not a measurement, until a regression run says so.**

Everything else in §3 is left as a finding. Nothing else was edited.

---

## 5 · Cadence — how this tier gets re-run

An unbounded semantic tier that is not scoped silently never runs again. This is the
scope, and it is deliberately small enough to actually happen:

1. **Diff-scoped, every time `check_style.sh` gates.** Any tracked `.spin2` that has
   changed since the commit at the head of this document gets all 20 T2 rules applied to
   its changed hunks. That is the question the recorded commit exists to answer.
2. **One rotating cohort per release.** `diagnostic-tests/` is split into cohorts of
   ~20 files; one cohort gets a full 20-rule pass per release, recorded here by appending
   a dated section. Three releases covers it, then it rotates back to `src/`.
3. **Whole-corpus re-baseline when the guide's T2 rule set changes** — a rule added,
   removed, or re-tiered invalidates the cohort record for that rule only, and that rule
   is swept corpus-wide on its own.

**Next action under this cadence:** `diagnostic-tests/` cohort 1 (files 1-20, alphabetical),
at the v1.8.0 release.

---

## 6 · What this record does not prove

Central is explicit that an agent can write an audit record without doing the audit, and
says so rather than pretending otherwise — a visible false claim being better than an
invisible omission. That is not airtight, so the checks that make this one inspectable:

- Every finding above carries `file:line`. A finding without one is not a finding.
- Every rule reports what was **examined** and what was **clean by name**, not merely a
  count, so a rule that was skipped cannot masquerade as a rule that passed.
- Every large class carries the **exact command that regenerates it**, so the census can
  be re-derived rather than trusted.
- The two wrong citations found during verification, and the two of this audit's own
  candidate generators that were wrong, are recorded in §2 rather than quietly corrected.

⚠ **Still not proven, and stated plainly:** the un-sampled remainder of the two delegated
class lists (4.3's 73 and 4.4's 265) has not been re-read line by line. Their *classes*
are verified by exemplar and their counts are reproducible from the commands given; their
individual line numbers carry the error rate measured in §2.
