#!/usr/bin/env bash
#
# check_git_env.sh -- is the git configuration this container actually USES the one
# we think we baked, and is anything in it a trap?
#
# WHY THIS EXISTS. The .devcontainer Dockerfile bakes identity into /etc/gitconfig and
# explains at length why the host's ~/.gitconfig must not govern here. That comment was
# true as intent and FALSE as description for an unknown number of weeks: the VS Code
# Dev Containers extension COPIES the host ~/.gitconfig in at every container start, and
# git precedence is system < global < local, so the copy silently outranked everything
# baked. Nothing broke, because both files happened to carry the same name and email --
# which is exactly why nobody noticed. A rule worth writing in a comment is worth
# writing in a checker (central SKILLS-AUTHORING.md, promoted from this project).
#
# ⭐ THE SHAPE THIS GUARDS AGAINST IS NOT "WRONG IDENTITY". It is a MECHANISM that is
# not the one documented, whose wrongness is currently masked by agreement between two
# files nobody compares. The day the host file diverges, the container silently follows
# the host. So CHECK 1 asserts the SOURCE, not the value.
#
# PORTABILITY: bash 3.2 (macOS system bash). The bench runs these too. No mapfile, no
# ${var,,}, no sed -i, no GNU-only flags.
#
# Exit: 0 = clean, 1 = at least one finding. Advisory by default; safe to gate on.

set -uo pipefail

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'
findings=0

echo "${CYAN}git environment -- is the config we use the config we baked?${NC}"
echo

# --- CHECK 1: identity must resolve from SYSTEM, not from a copied global -----------
echo "${CYAN}1. Identity resolves from the baked system config${NC}"
origin=$(git config --show-origin --get user.email 2>/dev/null | awk '{print $1}')
case "$origin" in
    file:/etc/gitconfig)
        echo "  ${GREEN}/etc/gitconfig -- the baked file governs, as documented.${NC}" ;;
    file:*.gitconfig|file:/home/*|file:/Users/*)
        echo "  ${RED}SHADOWED: identity comes from ${origin#file:}, not /etc/gitconfig.${NC}"
        echo "  ${RED}  git precedence is system < global < local, so a copied-in global${NC}"
        echo "  ${RED}  outranks everything the Dockerfile bakes. Set GIT_CONFIG_GLOBAL${NC}"
        echo "  ${RED}  (devcontainer.json containerEnv) to relocate 'global' away from${NC}"
        echo "  ${RED}  ~/.gitconfig. NOTE: the VALUE may still be correct -- that is the${NC}"
        echo "  ${RED}  masking, not an all-clear.${NC}"
        # Distinguish "never fixed" from "fixed, but this container predates the fix".
        # Without this a session reads SHADOWED, greps the Dockerfile, finds the fix
        # described, and concludes the fix does not work -- when the truth is that
        # containerEnv only applies from the next container start.
        dc="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.devcontainer/devcontainer.json"
        if [ -r "$dc" ] && grep -q 'GIT_CONFIG_GLOBAL' "$dc" 2>/dev/null; then
            echo "  ${YELLOW}  ^ THE FIX IS ALREADY COMMITTED: devcontainer.json declares${NC}"
            echo "  ${YELLOW}    GIT_CONFIG_GLOBAL, but containerEnv applies only from the${NC}"
            echo "  ${YELLOW}    NEXT container start. THIS container predates it. Rebuild${NC}"
            echo "  ${YELLOW}    (Dev Containers: Rebuild Container) and re-run this check.${NC}"
        else
            echo "  ${RED}  ^ AND NO FIX IS DECLARED: devcontainer.json does not set${NC}"
            echo "  ${RED}    GIT_CONFIG_GLOBAL. This is unaddressed, not merely pending.${NC}"
        fi
        findings=$((findings + 1)) ;;
    "")
        echo "  ${RED}NO user.email AT ALL -- commits will be refused or misattributed.${NC}"
        findings=$((findings + 1)) ;;
    *)
        echo "  ${YELLOW}Unrecognised origin: $origin -- look at it.${NC}"
        findings=$((findings + 1)) ;;
esac
echo

# --- CHECK 2: no required filter without its binary ---------------------------------
# `required = true` means git MUST fail if the filter cannot run. A required filter with
# no binary is a hard checkout/commit failure that stays INVISIBLE until some
# .gitattributes routes a path through it -- so absence of symptoms proves nothing.
echo "${CYAN}2. No 'required' filter whose binary is missing${NC}"
armed=0
for f in $(git config --name-only --get-regexp '^filter\..*\.required$' 2>/dev/null); do
    val=$(git config --get "$f" 2>/dev/null)
    [ "$val" = "true" ] || continue
    name=$(printf '%s' "$f" | sed -E 's/^filter\.(.*)\.required$/\1/')
    clean=$(git config --get "filter.$name.clean" 2>/dev/null)
    bin=$(printf '%s' "$clean" | awk '{print $1}')
    if [ -n "$bin" ] && ! command -v "$bin" >/dev/null 2>&1; then
        echo "  ${RED}ARMED TRAP: filter.$name.required=true but '$bin' is NOT INSTALLED.${NC}"
        echo "  ${RED}  Any .gitattributes routing a path through filter=$name makes${NC}"
        echo "  ${RED}  checkout and commit hard-fail. Remove the filter or install it.${NC}"
        armed=$((armed + 1)); findings=$((findings + 1))
    fi
done
if [ "$armed" -eq 0 ]; then
    echo "  ${GREEN}None armed.${NC}"
else
    # Say whether it is merely armed or actually live -- a count without its
    # interpretation is the thing D9 forbids.
    live=$(git ls-files ':(attr:filter)' 2>/dev/null | head -1)
    if [ -n "$live" ]; then
        echo "  ${RED}  AND IT IS LIVE: tracked paths already route through a filter.${NC}"
    else
        echo "  ${YELLOW}  Currently armed but NOT triggered: no .gitattributes routes${NC}"
        echo "  ${YELLOW}  any tracked path through a filter today. That is a measurement${NC}"
        echo "  ${YELLOW}  of today, not a property -- one .gitattributes line arms it.${NC}"
    fi
fi
echo

# --- CHECK 3: configured tool paths that do not exist here --------------------------
# A merge/difftool inherited from a macOS host points into /Applications. It is inert
# until someone runs `git mergetool`, and then it fails in a way that reads as a git
# problem rather than a config problem.
echo "${CYAN}3. Configured external tools exist on this machine${NC}"
missing=0
for k in merge.tool diff.tool; do
    t=$(git config --get "$k" 2>/dev/null)
    [ -n "$t" ] || continue
    section=$(printf '%s' "$k" | sed 's/\..*//')tool
    cmd=$(git config --get "$section.$t.cmd" 2>/dev/null)
    path=$(printf '%s' "$cmd" | sed -E 's/^[^/]*(\/[^"[:space:]]*).*/\1/')
    if [ -n "$path" ] && [ ! -e "$path" ]; then
        echo "  ${YELLOW}$k=$t -> $path does not exist here.${NC}"
        missing=$((missing + 1)); findings=$((findings + 1))
    fi
done
[ "$missing" -eq 0 ] && echo "  ${GREEN}None missing (or none configured).${NC}"
echo

# --- CHECK 4: the repo is reachable with the config as it stands ---------------------
echo "${CYAN}4. Remote reachable with the effective config${NC}"
if git rev-parse --git-dir >/dev/null 2>&1; then
    if timeout 25 git ls-remote --heads origin >/dev/null 2>&1; then
        echo "  ${GREEN}origin reachable -- auth works under the config actually in effect.${NC}"
    else
        echo "  ${YELLOW}origin NOT reachable. Could be network, credentials, or config.${NC}"
        echo "  ${YELLOW}Not counted as a finding -- this check cannot tell those apart.${NC}"
    fi
else
    echo "  ${YELLOW}Not inside a git repository; skipped.${NC}"
fi
echo

if [ "$findings" -eq 0 ]; then
    echo "${GREEN}Clean. The config in effect is the config we baked.${NC}"
else
    echo "${RED}$findings finding(s).${NC}"
fi
echo "  Scope: CHECKS 1-3 read the EFFECTIVE config (git config, all scopes merged),"
echo "  which is the only thing that governs behaviour. What this does NOT check:"
echo "  whether /etc/gitconfig's VALUES are the intended ones -- only where they win"
echo "  from. A correct value arriving from the wrong file is still CHECK 1's finding."

[ "$findings" -gt 0 ] && exit 1
exit 0
