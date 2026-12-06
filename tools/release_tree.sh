#!/usr/bin/env bash
#
# release_tree.sh -- materialise a released tag as a tree the seal can build from: tools/logs/release-trees/<tag>/, which
# git ignores, holding the tag's own files (git archive) and a marker, .release-tree, that says which tag, which commit,
# which edits and which files the tree is.
#
# Usage (from tools/, or by absolute path; it finds its own tree):
#   ./release_tree.sh <tag> [--no-edits]    make the tree (or find it made already); prints its path
#   ./release_tree.sh <tag> [--no-edits] --check   say whether the tree is made and current, and make nothing. It
#                                           judges: that the tag exists; that its edits can be read and digested;
#                                           that a tag with a sealable list names the commit the list pins, and the
#                                           list is usable; and, of a tree that is there, its marker (the tag's
#                                           commit now, the edits asked for, their text, the digest of its files) and
#                                           that its tools/ are this tree's own. A tree that is not there is refused
#                                           (exit 1). What only making the tree finds is not judged: the tag's
#                                           git archive, a src/ in it, a symbolic link or a FILE directive the seal
#                                           cannot vouch for in the tag's src/ or put there by an edit, and an edit
#                                           that does not apply
#   ./release_tree.sh --help
#
#   The tree's src/ is the tag's (git archive of src/, the scope the seal's rebuild archives too: nothing else of the tag is
#   in the tree), untouched, except for the edits the tag carries in release_tree_edits.json (release_tree_edit.py),
#   applied unless --no-edits. A tag whose src/ holds a symbolic link, or a FILE directive that is not in the one form the seal
#   reads (an optional label, FILE, one double-quoted plain name, nothing else) or whose name ends in .bin, .lst or .map (the
#   digest leaves those out), is not a plain file name, is not a regular file beside the including source or is not the only
#   file of that name in the tree (lib_seal.sh _seal_file_directive) is refused; a FILE of a file the digest reads is made. A tag
#   that has a sealable list is made only when it names the commit the list pins it to. Its tools/ is this tree's
#   run_test.sh and lib_*.sh: the tag's own run_test.sh is not the build command a seal records (it has no --build-only),
#   and the build command takes its include paths from the tree it sits in, so a build run from the release tree links the
#   release's driver and not this tree's.
#
#   The marker is five lines:
#       tag=<tag>
#       sha=<the 40 hex digits of the commit the tag names>
#       edits=<the edits the tree carries, comma separated, in the order applied; empty for none>
#       edits_md5=<the 32 hex digits of the md5 of those edits' text (release_tree_edit.py --edits-md5)>
#       digest=<the 32 hex digits of seal_tree_digest (lib_seal.sh) of the tree as made: every file of src/ but the
#               build's .bin, .lst and .map, and the tree's run_test.sh and lib_*.sh>
#   A tree that exists is reused only when its marker names the tag's commit now and the edits asked for, those edits'
#   text is the text the marker records, its files are the digest the marker records, and its tools/run_test.sh and
#   lib_*.sh are this tree's own now (a tree made by older tools is stale: remove it and make it again); otherwise it is
#   refused and left as it is (exit 1): this script never removes a tree that is there. A tag is the commit it names today, so a tag moved
#   after the tree was made is found out here, by every seal (lib_seal.sh), and on the bench; so is a file of the tree
#   changed after it was made, and so is edit text that changed after it was made. A seal also rebuilds the tree from
#   the commit and holds the one on disk to it (a marker written by hand over other files is not the tag's tree).
#
# A sealed row built from the tree carries the content tag=<tag>@<first 8 hex digits of the sha>[,seed=<edits>] and its
# source is a file of the tree (tools/lib_seal.sh).
#
# Exit: 0 the tree is there | 1 refused (no such tag, a tree that is not this tag's commit, these edits or its recorded
#       files, an edit that does not apply; with --check, no tree there) | 2 usage
#
# Bash 3.2 clean: no mapfile, no associative arrays.

set -u

TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
MARKER_NAME=".release-tree"
. "$TOOLS/lib_scope.sh" || { echo "release_tree: cannot source lib_scope.sh" >&2; exit 1; }
. "$TOOLS/lib_seal.sh" || { echo "release_tree: cannot source lib_seal.sh" >&2; exit 1; }

usage() {
    sed -n '/^# Usage/,/^#   \.\/release_tree.sh --help/p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
    exit 2
}

TAG=""
EDITS=1
CHECK=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --no-edits) EDITS=0; shift ;;
        --check) CHECK=1; shift ;;
        -h|--help) usage ;;
        -*) echo "release_tree: unknown option $1" >&2; usage ;;
        *) [[ -z "$TAG" ]] || usage; TAG="$1"; shift ;;
    esac
done
[[ -n "$TAG" ]] || usage
[[ "$TAG" =~ ^[A-Za-z0-9_-][A-Za-z0-9._-]*$ ]] || { echo "release_tree: a tag is a plain name that does not begin with a dot, not '$TAG'" >&2; exit 2; }

SHA="$(git -C "$ROOT" rev-parse --verify -q "refs/tags/$TAG^{commit}")"
if [[ ! "$SHA" =~ ^[0-9a-f]{40}$ ]]; then
    echo "release_tree: REFUSED -- there is no tag $TAG in $ROOT" >&2
    exit 1
fi

WANT_EDITS=""
if [[ "$EDITS" -eq 1 ]]; then
    names="$(python3 -I "$TOOLS/release_tree_edit.py" --list "$TAG")" || { echo "release_tree: REFUSED -- the edits of $TAG cannot be read" >&2; exit 1; }
    for n in $names; do
        WANT_EDITS="${WANT_EDITS}${WANT_EDITS:+,}$n"
    done
fi
# the edits' text as the manifest has it now, in the words the tree will name them (none named: no edit)
set -f
# shellcheck disable=SC2206  # edit names are plain words
EDIT_WORDS=(${WANT_EDITS//,/ })
set +f
EDITS_MD5="$(python3 -I "$TOOLS/release_tree_edit.py" --edits-md5 "$TAG" ${EDIT_WORDS[@]+"${EDIT_WORDS[@]}"})"
[[ "$EDITS_MD5" =~ ^[0-9a-f]{32}$ ]] || { echo "release_tree: REFUSED -- the text of the edits of $TAG cannot be digested" >&2; exit 1; }

# the trees' place is lib_scope.sh's (SEAL_RELEASE_TREES), its one owner: a place of its own, apart from the seeded-fault trees
TREE_BASE="$ROOT/${SEAL_RELEASE_TREES%/}"
DEST="$TREE_BASE/$TAG"

# A tag is a name that can be moved: a tag with a sealable list is the commit the list pins it to, or no tree is made (and
# none found made). A tag with no list seals nothing, and is not held to a pin.
if PIN_OUT="$(python3 -I "$TOOLS/release_tree_edit.py" --sealable "$TAG" 2>&1)"; then
    PINNED="$(printf '%s\n' "$PIN_OUT" | awk -F '\t' '$1 == "commit" { print $2 }')"
    if [[ "$PINNED" != "$SHA" ]]; then
        echo "release_tree: REFUSED -- the tag $TAG names $SHA now, and tools/release_tree_edits.json pins it to $PINNED: a moved tag is not the release" >&2
        exit 1
    fi
else
    PIN_RC=$?
    if [[ "$PIN_RC" -ne 3 ]]; then
        echo "release_tree: REFUSED -- the sealable list of $TAG is unusable: $(printf '%s' "$PIN_OUT" | tr '\n' ' ')" >&2
        exit 1
    fi
fi

if [[ -e "$DEST" ]]; then
    if seal_marker_load "$DEST/$MARKER_NAME"; then
        have_digest="$(seal_tree_digest "$DEST")" || have_digest=""
        if [[ "$SEAL_MK_TAG" == "$TAG" && "$SEAL_MK_SHA" == "$SHA" && "$SEAL_MK_EDITS" == "$WANT_EDITS" && "$SEAL_MK_EDITS_MD5" == "$EDITS_MD5" && "$have_digest" == "$SEAL_MK_DIGEST" ]]; then
            # its copied tools are the seal's build command and library: a tree made by other ones is not found made
            if STALE="$(_seal_tools_differ "$ROOT" "$DEST")"; then
                echo "release_tree: REFUSED -- $DEST is the tree of $TAG@${SHA:0:8}, but its tools/$STALE is not this tree's tools/$STALE: the tree is a stale copy. Remake it: rm -rf $DEST && $TOOLS/release_tree.sh $TAG" >&2
                exit 1
            fi
            echo "release_tree: $DEST is the tree of $TAG@${SHA:0:8}${WANT_EDITS:+ with edits $WANT_EDITS}, made already"
            exit 0
        fi
        echo "release_tree: REFUSED -- $DEST exists and its marker says tag=$SEAL_MK_TAG sha=$SEAL_MK_SHA edits=${SEAL_MK_EDITS:-none} edits_md5=$SEAL_MK_EDITS_MD5 digest=$SEAL_MK_DIGEST, and its files are digest ${have_digest:-unreadable}; this asks for tag=$TAG sha=$SHA edits=${WANT_EDITS:-none} edits_md5=$EDITS_MD5. Remove the tree yourself to make it again." >&2
    else
        echo "release_tree: REFUSED -- $DEST exists and has no usable marker ($SEAL_WHY). Remove the tree yourself to make it again." >&2
    fi
    exit 1
fi

if [[ "$CHECK" -eq 1 ]]; then
    echo "release_tree: REFUSED -- $DEST is not made. Make it: $TOOLS/release_tree.sh $TAG$([[ "$EDITS" -eq 1 ]] || printf ' --no-edits')" >&2
    exit 1
fi
mkdir -p "$TREE_BASE" || { echo "release_tree: cannot make $TREE_BASE" >&2; exit 1; }
TMP="$(mktemp -d "$TREE_BASE/.release-$TAG.XXXXXX")" || { echo "release_tree: cannot make a working directory in $TREE_BASE" >&2; exit 1; }
# the working directory is removed however this script ends (a moved tree leaves nothing at its path)
trap 'rm -rf "${TMP:?}"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
fail() {
    echo "release_tree: REFUSED -- $1" >&2
    exit 1
}

# src/ only, the scope the seal's rebuild archives (lib_seal.sh _seal_rebuild) and the digest reads
git -C "$ROOT" archive "$SHA" src | tar -x -C "$TMP"
RCS=("${PIPESTATUS[@]}")
[[ "${RCS[0]}" -eq 0 && "${RCS[1]}" -eq 0 ]] || fail "git archive of $TAG failed (git exit ${RCS[0]}, tar exit ${RCS[1]})"
[[ -d "$TMP/src" ]] || fail "$TAG holds no src/"
if FILE_HIT="$(_seal_file_directive "$TMP")"; then
    fail "$TAG's src/ holds a FILE directive or a symbolic link the seal cannot vouch for ($(_seal_file_why "$FILE_HIT"))"
fi
mkdir -p "$TMP/tools" || fail "cannot make the tree's tools/"
cp "$TOOLS/run_test.sh" "$TOOLS"/lib_*.sh "$TMP/tools/" || fail "cannot copy run_test.sh and lib_*.sh into the tree's tools/"
if [[ -n "$WANT_EDITS" ]]; then
    python3 -I "$TOOLS/release_tree_edit.py" "$TAG" "$TMP" || fail "an edit of $TAG does not apply"
    # an edit that wrote a FILE directive is read too
    if FILE_HIT="$(_seal_file_directive "$TMP")"; then
        fail "the edits of $TAG leave a FILE directive or a symbolic link the seal cannot vouch for in src/ ($(_seal_file_why "$FILE_HIT"))"
    fi
fi
DIGEST="$(seal_tree_digest "$TMP")" && [[ "$DIGEST" =~ ^[0-9a-f]{32}$ ]] || fail "cannot take the digest of the tree"
{
    echo "tag=$TAG"
    echo "sha=$SHA"
    echo "edits=$WANT_EDITS"
    echo "edits_md5=$EDITS_MD5"
    echo "digest=$DIGEST"
} > "$TMP/$MARKER_NAME" || fail "cannot write the marker"
chmod 755 "$TMP" || fail "cannot set the tree's mode"
# mv would move the tree into a directory that appeared at DEST since the check above, so none may be there
[[ ! -e "$DEST" ]] || fail "$DEST appeared while the tree was made (another run?): it is left as it is"
mv "$TMP" "$DEST" || fail "cannot move the tree into place"
if [[ -e "$DEST/$(basename "$TMP")" ]]; then
    rm -rf "${DEST:?}/$(basename "$TMP")"
    fail "$DEST appeared while the tree was moved: the tree was not put in its place"
fi
echo "release_tree: made $DEST ($TAG@${SHA:0:8}${WANT_EDITS:+, edits $WANT_EDITS})"
exit 0
