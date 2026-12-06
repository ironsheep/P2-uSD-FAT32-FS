#!/usr/bin/env bash
# lib_scope.sh -- the source-SHA scope, read from the one file that owns it.
#
# The scope is the set of paths whose state decides whether a bench result is reproducible
# ("did the source move"). It is declared ONCE, as SOURCE_SHA_SCOPE in .claude/baton-flip.conf,
# the file central's baton-flip.sh already reads for the flip guard. Every tool that needs
# the scope sources this file and asks; none of them spells the paths out. A check
# (check_source_scope.sh) fails when a tool spells them out again, or when the
# SOURCE_SHA_SCOPE slot in .claude/skill-conventions.md stops agreeing with the conf.
#
# Sourced, not run. Bash 3.2 clean (no mapfile, no associative arrays).
#
#   scope_load <repo-root>   -> 0: SOURCE_SCOPE is an array of paths, SOURCE_SCOPE_JOINED is
#                               them joined by ' + ' (for banners). Non-zero: the conf is
#                               missing, has no SOURCE_SHA_SCOPE, or has an empty value;
#                               SOURCE_SCOPE is empty and a reason is on stderr. A caller must
#                               treat that as "provenance unknown", never as "nothing moved".
#   seal_scope_load <repo-root>  -> SEAL_PATHS: the source scope plus tools/ (less tools/logs/), as
#                               pathspecs: what a sealed binary is held to (below)

SCOPE_CONF_REL=".claude/baton-flip.conf"

scope_load() {
    local root="$1" conf line value p
    SOURCE_SCOPE=()
    SOURCE_SCOPE_JOINED=""
    conf="$root/$SCOPE_CONF_REL"
    if [ ! -f "$conf" ]; then
        echo "lib_scope: $conf not found -- the source-SHA scope is unknown" >&2
        return 1
    fi
    line=$(grep -E '^SOURCE_SHA_SCOPE=' "$conf" | head -1)
    value="${line#SOURCE_SHA_SCOPE=}"
    value="${value%$'\r'}"
    # shellcheck disable=SC2086  # word-splitting the value into paths is the point
    for p in $value; do
        SOURCE_SCOPE+=("$p")
    done
    if [ "${#SOURCE_SCOPE[@]}" -eq 0 ]; then
        echo "lib_scope: $conf has no SOURCE_SHA_SCOPE value -- the source-SHA scope is unknown" >&2
        return 1
    fi
    for p in "${SOURCE_SCOPE[@]}"; do
        if [ -z "$SOURCE_SCOPE_JOINED" ]; then
            SOURCE_SCOPE_JOINED="$p"
        else
            SOURCE_SCOPE_JOINED="$SOURCE_SCOPE_JOINED + $p"
        fi
    done
    return 0
}

# seal_scope_load <repo-root> -> 0: SEAL_PATHS is an array of git pathspecs, the paths a sealed binary
# (tools/lib_seal.sh) depends on: the source scope above, and tools/, which holds the build command,
# the judging code and the seeded-fault definitions. tools/logs/ is excluded: it holds run logs, seals
# and seeded-fault trees, all generated. The other generated files in tools/ (*.bin, *.lst,
# __pycache__/) are gitignored, so git never lists them. Non-zero when the source scope cannot be
# read (scope_load's reason is on stderr), with SEAL_PATHS empty. SEAL_GENERATED is that excluded
# directory, and SEAL_SEED_TREES the place under it where seeded-fault trees are built (the one
# generated place a seeded-fault row's source may be). SEAL_RELEASE_TREES is the place under it where release trees
# (tools/release_tree.sh) are made, one directory per tag: a place of its own, so that no seeded-fault tree's name can be
# taken for a release tree's, or the other way about.
SEAL_GENERATED="tools/logs/"
SEAL_SEED_TREES="${SEAL_GENERATED}seed/"
SEAL_RELEASE_TREES="${SEAL_GENERATED}release-trees/"
# SEAL_FILE_LIB is the one place outside the source scope that a program is built from or reads a FILE from (the
# include path's tools/lib/). The seal's FILE rule (lib_seal.sh _seal_scan_dirs) scans the source scope and this.
SEAL_FILE_LIB="tools/lib/"
seal_scope_load() {
    SEAL_PATHS=()
    scope_load "$1" || return 1
    SEAL_PATHS=("${SOURCE_SCOPE[@]}" "tools/" ":(exclude)${SEAL_GENERATED}")
    return 0
}
