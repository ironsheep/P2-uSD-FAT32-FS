#!/usr/bin/env python3
"""
neg_arm_tree.py - build the negative-arm tree: the working-tree suites against the OLD driver

Usage:
    python3 -I neg_arm_tree.py --total-clusters-from fat-capacity [--compile]
    python3 -I neg_arm_tree.py --verify
    python3 -I neg_arm_tree.py --selftest

A negative arm runs the new suites against the driver they were written to catch. Six of them
(directory, dirhandle, defrag, multihandle, error_injection, guard_limb) call test getters the old
driver does not have, so they do not compile against it as it stands. This builds
tools/logs/f4-neg-shim/ as

  * a copy of tools/logs/f4-old/ (the driver at commit 07ad25d; never modified),
  * with every WORKING-TREE regression suite and isp_rt_utilities copied over src/regression-tests/,
  * the OLD src/UTILS/isp_fsck_utility.spin2 copied in for the format and fsck suites' arm,
  * the old formatter and fsck each given ONE method the format and fsck suites call (UTILITY_SHIMS):
    formatVolume() formats the whole card with the label (the old formatter cannot size a
    volume), and getUnsupportedCount() returns 0 (the old fsck refuses nothing as unsupported).
    Each is inserted ahead of the file's `PUB stop()`; removing it restores the old md5,
  * and the old driver patched by INSERTING, inside its existing `#ifdef SD_INCLUDE_DEBUG` region,
    ahead of debugGetDirSec(), two DEBUG-tier getters and two stubs:
        debugGetDataSec()        root_sec. In the old driver do_mount sets
                                 root_sec := fat_sec + 2 * sec_per_fat, which is the first
                                 sector of the data region (cluster 2); the root directory is
                                 always cluster 2 there. 0 when not mounted, as in the new driver.
        debugGetTotalClusters()  see --total-clusters-from below.
        setTestMaxDirEntries()   a stub that changes nothing: the old driver has no directory size
                                 limit, so the directory-limit test runs against a driver that
                                 ignores the limit, which is what it is there to show.
        volumeFlagsAtMount()     returns $FF, none of the VF_ codes: the old driver keeps no
                                 volume flags, so every flag check fails, as it must.
    and by INSERTING a CON block of the driver constants the working-tree suites use that the old
    driver lacks (SHIM_CONSTANTS), ahead of its `CON ' 8.3 Short Filename (SFN) constants` block.
    The patch adds methods and constants only. No existing line of the driver changes. A constant
    emits no code and no data, so the old driver's code and DAT layout are unchanged by that
    block, so a program built without the DEBUG flag compiles to the same size with it as without.

  * testInvalidateCacheRange() cannot be shimmed: it needs the new worker command. A
    multihandle suite that calls it is therefore built WITHOUT its three sign-bit tests (the method
    testCacheRangeSignBit keeps its group line and a note); the titles are printed as
    "argued by reading". The rest of that suite is built and runs. A whole-suite refusal was
    not chosen because the other 90-odd checks of that suite are exactly the ones a negative arm
    on the reader-boundary and unmount faults needs.

--total-clusters-from
    The new driver's volumeClusterCount() needs the BPB total sector count. The old driver does
    not keep it (do_mount stores sec_per_clus, sec_per_fat, fat_sec, vbr_sec and root_sec, and
    reads the rest of the boot sector into a buffer it then reuses), and reading the card from
    inside the driver is not allowed here. So this option has no default:
        refuse         build nothing (the answer is still open)
        fat-capacity   (sec_per_fat << 7) - 2, the cells the FAT has for clusters. NOT the new
                       driver's number: it is larger whenever the FAT has spare cells, so a
                       suite that plants "one past the volume" lands inside the FAT's cells.
                       Provisional; it exists so that compiles can be checked.

--compile  compile every regression suite (SD_RT_*_tests.spin2) inside the new tree with that
           tree's tools/compile_one.sh and report each result (exit 1 if any fails).
--verify   check an existing tree: the patched driver, with the inserted block removed, hashes
           to the old driver's md5.

Exit status: 0 done, 1 refused or a check or compile failed, 2 usage.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OLD_REL = os.path.join("tools", "logs", "f4-old")
DEST_REL = os.path.join("tools", "logs", "f4-neg-shim")
DRIVER_REL = os.path.join("src", "micro_sd_fat32_fs.spin2")
FSCK_REL = os.path.join("src", "UTILS", "isp_fsck_utility.spin2")
SUITES_REL = os.path.join("src", "regression-tests")
OLD_DRIVER_MD5 = "1cb7b5cb06793f55a47e2da50ca1abcb"
SKIPPED = (".pnut-cache", "*.bin", "*.binary", "*.map", "*.lst", "*.obj", "*.flash", "__pycache__")

ANCHOR = "PUB debugGetDirSec() : sector\n"
CONST_ANCHOR = "CON ' 8.3 Short Filename (SFN) constants\n"

# Driver constants the working-tree suites use (as sd.NAME) that the old driver does not define:
# (name, value, what it is). build() refuses when the old driver already defines one.
SHIM_CONSTANTS = (
    ("FSINFO_TRAIL_SIG", "$AA55_0000", "FSInfo trail signature"),
    ("ATTR_LFN_MASK", "$3F", "attribute bits compared against ATTR_LFN to recognise a long filename entry"),
    ("FAT1_CELL_OFFSET", "4", "byte offset of FAT[1] in the first sector of each FAT"),
    ("FAT1_CLEAN_SHUTDOWN", "$0800_0000", "FAT[1] ClnShutBitMask (fatgen103)"),
    ("FAT1_NO_DISK_ERROR", "$0400_0000", "FAT[1] HrdErrBitMask (fatgen103)"),
    ("VF_NONE", "$00", "volumeFlagsAtMount(): clean and no disk error"),
    ("VF_NOT_CLEAN", "$01", "volumeFlagsAtMount(): clean-shutdown bit was 0"),
    ("VF_DISK_ERROR", "$02", "volumeFlagsAtMount(): hard-error bit was 0"),
    ("FAT32_MAX_CLUSTERS", "$0FFF_FFF5", "most data clusters a FAT32 volume can number"),
    ("FAT32_MAX_FAT_SECTORS", "$0020_0000", "sectors in the largest FAT a 28-bit cell can fill"),
    ("FAT32_MIN_CLUSTERS", "65_525", "fewest data clusters a FAT32 volume can have (fatgen103)"),
    ("DIR_ENTRY_KANJI", "$05", "DIR_Name[0] that stands in for $E5"),
)

# Utility methods the working-tree format and fsck suites call that the old utilities lack:
# (path from the tree root, the old file's md5, the anchor the method goes ahead of, the method).
# Each is added and nothing else changes; build() verifies that removing it restores the md5.
UTILITY_SHIMS = (
    (os.path.join("src", "UTILS", "isp_format_utility.spin2"), "528a5a4071dda81d9592ec2949c49b53",
     "PUB stop()\n",
     """PUB formatVolume(cs, mosi, miso, sck, pLabel, volumeSectors) : bSuccess
'' NEGATIVE-ARM SHIM: this formatter cannot size a volume, so the size is ignored and the
'' whole card is formatted with the label, which is what this formatter does.
''
'' @returns bSuccess - formatWithLabel()'s result

    volumeSectors := volumeSectors
    bSuccess := formatWithLabel(cs, mosi, miso, sck, pLabel)

"""),
    (os.path.join("src", "UTILS", "isp_fsck_utility.spin2"), "b1a20acf143974e5de1bc5854fe5fff8",
     "PUB stop()\n",
     """PUB getUnsupportedCount() : count
'' NEGATIVE-ARM SHIM: this utility refuses no volume feature as unsupported.
''
'' @returns count - Always 0

    count := 0

"""),
)

VOLUME_FLAGS_STUB = """PUB volumeFlagsAtMount() : volFlags
'' DEBUG (negative-arm shim): This driver keeps no volume flags. $FF is none of the VF_ codes,
'' so every check of the flags fails here, as it must on a driver without them.
''
'' @returns volFlags - Always $FF

  volFlags := $FF

"""

DATA_SEC_GETTER = """PUB debugGetDataSec() : sector
'' DEBUG (negative-arm shim): Return the first sector of the data region, cluster 2's first
'' sector. In this driver root_sec is set at mount to fat_sec + 2 * sec_per_fat, which is that
'' sector; the root directory is cluster 2.
''
'' @returns sector - First sector of the data region (0 when not mounted)

  sector := root_sec

"""

TOTAL_CLUSTERS_GETTERS = {
    "fat-capacity": """PUB debugGetTotalClusters() : count
'' DEBUG (negative-arm shim): Return the clusters the FAT has cells for, cells 0 and 1 aside.
'' This driver does not keep the BPB total sector count, so this is not the count the volume's
'' data region holds; it is never smaller than it.
''
'' @returns count - (sectors per FAT * 128) - 2 (0 when not mounted)

  count := (sec_per_fat << 7) - ROOT_CLUSTER

""",
}

MAX_DIR_ENTRIES_STUB = """PUB setTestMaxDirEntries(maxEntries)
'' TEST HOOK (negative-arm shim): This driver has no directory size limit, so the call changes
'' nothing.
''
'' @param maxEntries - Ignored

  maxEntries := maxEntries

"""


def constants_block():
    lines = ["CON ' (negative-arm shim) driver constants the working-tree suites use that this driver lacks\n"]
    for name, value, what in SHIM_CONSTANTS:
        lines.append("  %-18s = %s  ' %s\n" % (name, value, what))
    lines.append("\n")
    return "".join(lines)

SIGN_BIT_METHOD_HEAD = 'PRI testCacheRangeSignBit() | cleared\n'
SIGN_BIT_GROUP = '    utils.startTestGroup(@"Cache Range Invalidation Across Sector 2^31")\n'


class Refused(Exception):
    pass


def md5_of(data):
    return hashlib.md5(data).hexdigest()


def read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def write_atomic(path, text):
    """Encode first, write a temporary file beside the target, then os.replace."""
    encoded = text.encode("utf-8")
    temp = path + ".shim-tmp"
    with open(temp, "wb") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def insert_block(driver_text, block, anchor=ANCHOR):
    """The driver text with block inserted ahead of the anchor; refused unless the anchor
    occurs exactly once."""
    found = driver_text.count(anchor)
    if found != 1:
        raise Refused("the patch anchor %r occurs %d time(s) in the driver, not exactly once"
                      % (anchor.strip(), found))
    return driver_text.replace(anchor, block + anchor, 1)


def inserted_block(total_source):
    if total_source not in TOTAL_CLUSTERS_GETTERS:
        raise Refused("--total-clusters-from %s builds nothing: the old driver keeps no BPB total "
                      "sector count (see the module docstring)" % total_source)
    return DATA_SEC_GETTER + TOTAL_CLUSTERS_GETTERS[total_source] + MAX_DIR_ENTRIES_STUB + VOLUME_FLAGS_STUB


def patch_utilities(dest):
    """Add each UTILITY_SHIMS method to the old tree's utility, refused unless the file is the
    declared old one and its anchor occurs exactly once; then verify that removing the method
    restores the old md5."""
    for rel, old_md5, anchor, block in UTILITY_SHIMS:
        path = os.path.join(dest, rel)
        raw = read_bytes(path)
        if md5_of(raw) != old_md5:
            raise Refused("%s hashes to %s, not the old utility's %s" % (path, md5_of(raw), old_md5))
        write_atomic(path, insert_block(raw.decode("utf-8"), block, anchor))
        if not verify_utility(path, old_md5, anchor, block):
            raise Refused("%s does not reduce to the old utility once the method is removed" % path)


def verify_utility(path, old_md5, anchor, block):
    text = read_bytes(path).decode("utf-8")
    if text.count(block + anchor) != 1:
        return False
    return md5_of(text.replace(block + anchor, anchor, 1).encode("utf-8")) == old_md5


def refuse_defined_constants(driver_text):
    """Refused when the old driver already defines a constant the shim would add: a second
    definition would change what the driver means."""
    for name, _value, _what in SHIM_CONSTANTS:
        if re.search(r"^\s*%s\s*=" % re.escape(name), driver_text, re.MULTILINE):
            raise Refused("the old driver already defines %s" % name)


def patch_text(driver_text, total_source):
    """The old driver text with both inserted blocks."""
    refuse_defined_constants(driver_text)
    text = insert_block(driver_text, inserted_block(total_source))
    return insert_block(text, constants_block(), CONST_ANCHOR)


def patch_driver(driver_path, total_source, expect_md5):
    raw = read_bytes(driver_path)
    if md5_of(raw) != expect_md5:
        raise Refused("%s hashes to %s, not the old driver's %s" % (driver_path, md5_of(raw), expect_md5))
    write_atomic(driver_path, patch_text(raw.decode("utf-8"), total_source))
    return inserted_block(total_source)


def verify_driver(driver_path, total_source, expect_md5):
    """True when the driver, with the two inserted blocks removed, is the old driver byte for byte."""
    block = inserted_block(total_source)
    consts = constants_block()
    text = read_bytes(driver_path).decode("utf-8")
    if text.count(block + ANCHOR) != 1 or text.count(consts + CONST_ANCHOR) != 1:
        return False
    restored = text.replace(block + ANCHOR, ANCHOR, 1).replace(consts + CONST_ANCHOR, CONST_ANCHOR, 1)
    return md5_of(restored.encode("utf-8")) == expect_md5


def copy_file_atomic(src, dst):
    write_bytes_atomic(dst, read_bytes(src))


def write_bytes_atomic(path, data):
    temp = path + ".shim-tmp"
    with open(temp, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def strip_sign_bit_tests(suite_text):
    """The multihandle suite without the three tests that call testInvalidateCacheRange().
    Returns (new text, the titles removed). A suite that holds no such method and makes no such call is
    returned as it is, with no title. Refused when the method occurs more than once, or when the call is
    made with no such method."""
    if suite_text.count(SIGN_BIT_METHOD_HEAD) == 0 and "testInvalidateCacheRange" not in suite_text:
        return suite_text, []
    if suite_text.count(SIGN_BIT_METHOD_HEAD) != 1:
        raise Refused("testCacheRangeSignBit occurs %d time(s) in the suite, not exactly once"
                      % suite_text.count(SIGN_BIT_METHOD_HEAD))
    start = suite_text.index(SIGN_BIT_METHOD_HEAD)
    group = suite_text.index(SIGN_BIT_GROUP, start)
    end = suite_text.index("\nPRI ", group)                      # the next method
    body = suite_text[group + len(SIGN_BIT_GROUP):end]
    titles = re.findall(r'startTest\(@"([^"]*)"\)', body)
    if len(titles) != 3 or body.count("testInvalidateCacheRange") != 3:
        raise Refused("the sign-bit method no longer holds the three expected tests (found %d titles)"
                      % len(titles))
    note = ('    debug("  [negative-arm shim] the three sign-bit tests are not built: '
            'testInvalidateCacheRange() needs the new worker command")\n')
    return suite_text[:group + len(SIGN_BIT_GROUP)] + note + suite_text[end:], titles


def build(root, total_source, old_rel=OLD_REL, dest_rel=DEST_REL, old_md5=OLD_DRIVER_MD5, out=print):
    old = os.path.join(root, old_rel)
    dest = os.path.join(root, dest_rel)
    inserted_block(total_source)                                   # refuse before anything is made
    if not os.path.isdir(old):
        raise Refused("%s is not there" % old)
    if md5_of(read_bytes(os.path.join(old, DRIVER_REL))) != old_md5:
        raise Refused("the old tree's driver is not md5 %s" % old_md5)
    if os.path.exists(dest):
        raise Refused("%s exists; remove it yourself to rebuild" % dest)
    shutil.copytree(old, dest, ignore=shutil.ignore_patterns(*SKIPPED))
    patch_driver(os.path.join(dest, DRIVER_REL), total_source, old_md5)

    suites_src = os.path.join(root, SUITES_REL)
    suites_dst = os.path.join(dest, SUITES_REL)
    copied = 0
    for name in sorted(os.listdir(suites_src)):
        if name.endswith(".spin2"):
            copy_file_atomic(os.path.join(suites_src, name), os.path.join(suites_dst, name))
            copied += 1
    copy_file_atomic(os.path.join(old, FSCK_REL), os.path.join(dest, FSCK_REL))
    out("copied %d working-tree .spin2 file(s) into %s" % (copied, SUITES_REL))
    out("old isp_fsck_utility.spin2 copied in for the format and fsck suites")
    patch_utilities(dest)
    out("patched utilities: %s; each verified to reduce to the old file"
        % ", ".join(os.path.basename(s[0]) + " +" + s[3].split("(")[0].split()[-1] for s in UTILITY_SHIMS))

    multihandle = os.path.join(suites_dst, "SD_RT_multihandle_tests.spin2")
    new_text, titles = strip_sign_bit_tests(read_bytes(multihandle).decode("utf-8"))
    write_atomic(multihandle, new_text)
    for title in titles:
        out("ARGUED BY READING (not built, needs testInvalidateCacheRange): %s" % title)
    out("patched driver: debugGetDataSec() = root_sec; debugGetTotalClusters() from %s%s; "
        "setTestMaxDirEntries() and volumeFlagsAtMount() stubs; constants %s"
        % (total_source, " (PROVISIONAL: not the new driver's count)" if total_source == "fat-capacity" else "",
           ", ".join(c[0] for c in SHIM_CONSTANTS)))
    if not verify_driver(os.path.join(dest, DRIVER_REL), total_source, old_md5):
        raise Refused("the patched driver does not reduce to the old driver once the blocks are removed")
    out("verified: the patched driver minus the inserted blocks hashes to %s" % old_md5)
    return dest


def compile_all(dest, out=print):
    failed = 0
    script = os.path.join(dest, "tools", "compile_one.sh")
    suites = sorted(n[:-len(".spin2")] for n in os.listdir(os.path.join(dest, SUITES_REL))
                    if n.startswith("SD_RT_") and n.endswith("_tests.spin2"))
    for name in suites:
        path = os.path.join(dest, SUITES_REL, name + ".spin2")
        proc = subprocess.run([script, path], capture_output=True, text=True, cwd=os.path.join(dest, "tools"))
        lines = [l for l in (proc.stdout + proc.stderr).splitlines()
                 if "OK" in l or "FAIL" in l.upper() or "rror" in l]
        out("%s: exit %d" % (name, proc.returncode))
        for line in lines[:12]:
            out("    " + re.sub(r"\x1b\[[0-9;]*m", "", line))
        if proc.returncode != 0:
            failed += 1
    out("compile: %d of %d failed" % (failed, len(suites)))
    return failed


def selftest():
    failures = 0

    def expect(title, condition):
        nonlocal failures
        if not condition:
            failures += 1
        print("selftest: %-72s %s" % (title, "ok" if condition else "WRONG"))

    original = "C\n" + CONST_ANCHOR + "  X = 1\nA\n" + ANCHOR + "  sector := 1\nB\n"
    block = inserted_block("fat-capacity")
    try:
        insert_block("A\nB\n", block)
        expect("a driver without the anchor is refused", False)
    except Refused:
        expect("a driver without the anchor is refused", True)
    try:
        insert_block(original + ANCHOR, block)
        expect("a driver with the anchor twice is refused", False)
    except Refused:
        expect("a driver with the anchor twice is refused", True)
    try:
        inserted_block("refuse")
        expect("--total-clusters-from refuse builds nothing", False)
    except Refused:
        expect("--total-clusters-from refuse builds nothing", True)

    work = tempfile.mkdtemp(prefix=".neg-selftest-", dir=os.path.join(ROOT, "tools", "logs"))
    try:
        mini = os.path.join(work, "driver.spin2")
        with open(mini, "wb") as handle:
            handle.write(original.encode("utf-8"))
        expected = md5_of(original.encode("utf-8"))
        try:
            patch_driver(mini, "fat-capacity", "0" * 32)
            expect("a driver that is not the declared old one is refused", False)
        except Refused:
            expect("a driver that is not the declared old one is refused", True)
        expect("a refusal leaves the driver as it was", read_bytes(mini).decode("utf-8") == original)
        patch_driver(mini, "fat-capacity", expected)
        patched = read_bytes(mini).decode("utf-8")
        expect("the patch is the two blocks inserted ahead of their anchors, nothing else",
               patched == "C\n" + constants_block() + CONST_ANCHOR + "  X = 1\nA\n" + block + ANCHOR
               + "  sector := 1\nB\n")
        try:
            refuse_defined_constants("  FSINFO_TRAIL_SIG = 1\n")
            expect("a constant the driver already defines is refused", False)
        except Refused:
            expect("a constant the driver already defines is refused", True)
        expect("no temporary file is left behind", not os.path.exists(mini + ".shim-tmp"))
        expect("removing the inserted block restores the original md5",
               verify_driver(mini, "fat-capacity", expected))
        with open(mini, "ab") as handle:
            handle.write(b"extra\n")
        expect("any other change to the driver fails the verification",
               not verify_driver(mini, "fat-capacity", expected))

        old_driver = os.path.join(ROOT, OLD_REL, DRIVER_REL)
        if os.path.exists(old_driver):
            copy = os.path.join(work, "old.spin2")
            shutil.copyfile(old_driver, copy)
            expect("the real old driver hashes to the declared md5", md5_of(read_bytes(copy)) == OLD_DRIVER_MD5)
            patch_driver(copy, "fat-capacity", OLD_DRIVER_MD5)
            expect("the real old driver patched: block removed, md5 is the old one again",
                   verify_driver(copy, "fat-capacity", OLD_DRIVER_MD5))
            expect("the real old driver patched: md5 is no longer the old one",
                   md5_of(read_bytes(copy)) != OLD_DRIVER_MD5)
        else:
            print("selftest: %s is absent; the real-driver cases were NOT run" % old_driver)

        for rel, old_md5, anchor, block in UTILITY_SHIMS:
            old_util = os.path.join(ROOT, OLD_REL, rel)
            name = os.path.basename(rel)
            if not os.path.exists(old_util):
                print("selftest: %s is absent; its shim case was NOT run" % old_util)
                continue
            copy = os.path.join(work, name)
            shutil.copyfile(old_util, copy)
            text = read_bytes(copy).decode("utf-8")
            write_atomic(copy, insert_block(text, block, anchor))
            expect("%s: the shim method added, then removed, restores the old md5" % name,
                   verify_utility(copy, old_md5, anchor, block))

        suite = ("PUB x()\n\nPRI testCacheRangeSignBit() | cleared\n' doc\n\n"
                 '    utils.startTestGroup(@"Cache Range Invalidation Across Sector 2^31")\n\n'
                 '    utils.startTest(@"one")\n    cleared := sd.testInvalidateCacheRange(1, 2, 3)\n'
                 '    utils.startTest(@"two")\n    cleared := sd.testInvalidateCacheRange(1, 2, 3)\n'
                 '    utils.startTest(@"three")\n    cleared := sd.testInvalidateCacheRange(1, 2, 3)\n'
                 "\nPRI next()\n    x := 1\n")
        stripped, titles = strip_sign_bit_tests(suite)
        expect("the three sign-bit tests are removed and named",
               titles == ["one", "two", "three"] and "sd.testInvalidateCacheRange(" not in stripped
               and "PRI next()" in stripped and "startTestGroup" in stripped)
        try:
            strip_sign_bit_tests(suite.replace('startTest(@"two")', 'startTest(@"2")').replace(
                "    cleared := sd.testInvalidateCacheRange(1, 2, 3)\n", "", 1))
            expect("a method that no longer holds three calls is refused", False)
        except Refused:
            expect("a method that no longer holds three calls is refused", True)
        plain = "PUB x()\n\nPRI next()\n    x := 1\n"
        expect("a suite with no sign-bit method and no such call is returned as it is, with no title",
               strip_sign_bit_tests(plain) == (plain, []))
        try:
            strip_sign_bit_tests(plain + "    cleared := sd.testInvalidateCacheRange(1, 2, 3)\n")
            expect("the call with no sign-bit method is refused", False)
        except Refused:
            expect("the call with no sign-bit method is refused", True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("selftest: %s" % ("all cases behaved" if failures == 0 else "%d case(s) WRONG" % failures))
    return 0 if failures == 0 else 1


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--total-clusters-from", choices=("refuse", "fat-capacity"))
    parser.add_argument("--compile", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.verify:
        source = args.total_clusters_from or "fat-capacity"
        ok = verify_driver(os.path.join(ROOT, DEST_REL, DRIVER_REL), source, OLD_DRIVER_MD5)
        print("verify: %s" % ("the patched driver reduces to the old driver" if ok else "DOES NOT reduce"))
        return 0 if ok else 1
    if not args.total_clusters_from:
        parser.error("give --total-clusters-from (refuse or fat-capacity), --verify or --selftest")
    try:
        dest = build(ROOT, args.total_clusters_from)
    except Refused as exc:
        print("REFUSED: %s" % exc)
        return 1
    print("made %s" % dest)
    if args.compile:
        return 1 if compile_all(dest) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
