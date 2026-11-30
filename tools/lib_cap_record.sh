#!/bin/sh
# lib_cap_record.sh -- the record of a DEBUG-data gate pass, in one place, because two scripts read it and a
# third writes it.
#
# check_debug_cap.sh writes a record when its --suites run, or its run of one regression suite, passes on a clean
# source scope. baton_pre_flip_hook.sh looks the record up so the flip does not repeat the sweep (a long compile run),
# and check_suite_audits.sh --sheet refuses a sheet whose suites have no record. All three must compute the key the
# same way, so the key is computed here and nowhere else.
#
# A record is tools/logs/pre_flip_debug_cap/<NAME>.pass (gitignored), one line, the key. NAME is ALL-SUITES for the
# --suites run, or a suite's file name. The key holds four things:
#   scope     the commit where the source scope last changed (git log -1 --format=%H -- <scope paths>)
#   compiler  the installed pnut-ts version
#   checker   the cksum of check_debug_cap.sh
#   lib       the cksum of lib_timeout.sh
# A pass is only sound on a clean scope: the commit then fixes every byte the check compiled. Only a pass is recorded.
#
# Sourced, not run. POSIX sh (the flip hook runs under /bin/sh). Every function takes the tools/ directory first.
# CAP_ROOT, when set, is the repository root git is asked about (default: the current directory).
#
#   cap_scope_sha <paths...>         -> the full SHA of the commit where those paths last changed
#   cap_scope_dirty <paths...>       -> prints what is uncommitted in those paths or staged; empty when clean
#   cap_key <tools> <scope-sha>      -> sets CAP_COMPILER and CAP_KEY
#   cap_record_matches <tools> <name>-> 0 when the record holds exactly CAP_KEY (and the compiler was readable)
#   cap_record_write <tools> <name>  -> writes CAP_KEY as the record (nothing when the compiler was unreadable)

cap_git() { git -C "${CAP_ROOT:-.}" "$@"; }

cap_scope_sha() {
	cap_git log -1 --format=%H -- "$@" 2>/dev/null
}

cap_scope_dirty() {
	cap_git status --porcelain -- "$@"
	cap_git diff --cached --name-only
}

cap_key() {
	CAP_COMPILER=$(pnut-ts --version 2>&1 | grep -m 1 -o 'PNut-TS: v[0-9.]*' || true)
	CAP_KEY="scope=$2 compiler=${CAP_COMPILER:-unreadable} checker=$(cksum < "$1/check_debug_cap.sh") lib=$(cksum < "$1/lib_timeout.sh")"
}

cap_record_matches() {
	[ -n "$CAP_COMPILER" ] && [ -f "$1/logs/pre_flip_debug_cap/$2.pass" ] && [ "$(cat "$1/logs/pre_flip_debug_cap/$2.pass")" = "$CAP_KEY" ]
}

cap_record_write() {
	[ -n "$CAP_COMPILER" ] || return 0
	mkdir -p "$1/logs/pre_flip_debug_cap"
	printf '%s\n' "$CAP_KEY" > "$1/logs/pre_flip_debug_cap/$2.pass"
}
