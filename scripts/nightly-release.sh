#!/usr/bin/env bash
# Helpers for .github/workflows/nightly-release.yml, kept here so they can be run by hand.
#
#   scripts/nightly-release.sh plan            prints key=value lines: build, target, base, reason
#   scripts/nightly-release.sh notes BASE TGT  prints the changes between two commits as a Markdown list
#   scripts/nightly-release.sh readme FILE     rewrites the nightly block of README.md from env vars
#
# The nightly is one rolling prerelease under the tag `nightly`. A night is built only when main has
# commits that are not yet in it (or, before the first nightly, not in the last vX.Y.Z release) and
# the CI `check` job passed on that commit. The README commit this workflow pushes itself is never
# counted as a change, so a quiet night stays quiet.
set -euo pipefail

BOT_SUBJECT='docs: nightly build notes'

# Commits in BASE..TARGET on main's first-parent line, oldest first, without our own README commits.
changes() {
  git log --first-parent --reverse --format=%H --invert-grep --grep="^$BOT_SUBJECT" "$1..$2"
}

# The CI workflow's `check` job (clippy twice and the whole test suite) on exactly this commit.
ci_result() {
  gh api "repos/$GITHUB_REPOSITORY/commits/$1/check-runs?check_name=check&per_page=100" \
    --jq '[.check_runs[] | select(.app.slug == "github-actions")] | sort_by(.started_at) | last | .conclusion // "missing"'
}

plan() {
  local main=${MAIN_REF:-origin/main} head target='' prev='' stable base count sha ci skipped=''
  head=$(git log -1 --format=%H --invert-grep --grep="^$BOT_SUBJECT" "$main")
  if p=$(git rev-parse -q --verify 'refs/tags/nightly^{commit}') && git merge-base --is-ancestor "$p" "$head"; then
    prev=$p
  fi
  stable=$(git describe --tags --abbrev=0 --match 'v[0-9]*' "$head" 2>/dev/null || true)
  if [ -n "$prev" ]; then
    base=$prev
  elif [ -n "$stable" ]; then
    base=$(git rev-parse "$stable^{commit}")
  else
    base=$(git rev-list --max-parents=0 "$head" | tail -1)
  fi
  # The newest commit on main, after the base, whose CI passed. A newer one that failed CI or is
  # still running waits for another night.
  while read -r sha; do
    ci=$(ci_result "$sha")
    if [ "$ci" = success ]; then target=$sha; break; fi
    skipped="$skipped ${sha:0:7}($ci)"
  done < <(changes "$base" "$head" | tac)
  if [ -z "$target" ] && [ "${FORCE:-false}" = true ] && [ "$(ci_result "$base")" = success ]; then
    target=$base
  fi
  echo "base=$base"
  if [ -z "$target" ]; then
    echo "target=$head"
    echo "count=0"
    echo "build=false"
    if [ -z "$skipped" ]; then
      echo "reason=nothing new on main since ${prev:+the last nightly}${prev:-$stable}"
    else
      echo "reason=no new commit on main has a green CI check:$skipped"
    fi
    return
  fi
  count=$(changes "$base" "$target" | wc -l)
  echo "target=$target"
  echo "count=$count"
  echo "build=true"
  echo "reason=$count new change(s) up to ${target:0:7}, CI green${skipped:+; not yet included, CI not green:$skipped}"
}

notes() {
  local sha subject body title num
  while read -r sha; do
    subject=$(git log -1 --format=%s "$sha")
    num=''
    if [[ $subject =~ ^Merge\ pull\ request\ \#([0-9]+) ]]; then
      num=${BASH_REMATCH[1]}
      body=$(git log -1 --format=%b "$sha" | sed '/^[[:space:]]*$/d' | head -1)
      title=${body:-$subject}
    else
      title=$subject
      if [[ $title =~ \ \(\#([0-9]+)\)$ ]]; then
        num=${BASH_REMATCH[1]}
        title=${title% (#*)}
      fi
    fi
    # Drop the [label] tags the title bot reads.
    title=$(sed -E 's/^(\[[^]]*\][[:space:]]*)+//' <<<"$title")
    if [ -n "$num" ]; then
      echo "- $title (#$num, \`${sha:0:7}\`)"
    else
      echo "- $title (\`${sha:0:7}\`)"
    fi
  done < <(changes "$1" "$2")
}

# Env: NIGHTLY_DATE, NIGHTLY_SHA, NIGHTLY_URL, NIGHTLY_CHANGES (file with the Markdown list).
readme() {
  local file=$1 block total shown=15
  total=$(grep -c '^- ' "$NIGHTLY_CHANGES" || true)
  block=$(mktemp)
  {
    echo '<!-- nightly:start -->'
    echo "**Latest nightly: [${NIGHTLY_DATE}, \`${NIGHTLY_SHA:0:7}\`](${NIGHTLY_URL})**, built automatically from \`main\` after CI passed. Not tested on hardware; the tested release is the latest \`vX.Y.Z\`. New since the previous nightly or release:"
    echo
    head -n "$shown" "$NIGHTLY_CHANGES"
    if [ "$total" -gt "$shown" ]; then
      echo "- and $((total - shown)) more, listed in the [release notes](${NIGHTLY_URL})"
    fi
    echo '<!-- nightly:end -->'
  } >"$block"
  grep -q '^<!-- nightly:start -->$' "$file" || { echo "no nightly block in $file" >&2; exit 1; }
  awk -v blockfile="$block" '
    /^<!-- nightly:start -->$/ { while ((getline line < blockfile) > 0) print line; skip = 1; next }
    /^<!-- nightly:end -->$/   { skip = 0; next }
    !skip
  ' "$file" >"$file.new"
  mv "$file.new" "$file"
  rm -f "$block"
}

case "${1:-}" in
  plan) plan ;;
  notes) notes "$2" "$3" ;;
  readme) readme "$2" ;;
  *) echo "usage: $0 plan | notes BASE TARGET | readme FILE" >&2; exit 2 ;;
esac
