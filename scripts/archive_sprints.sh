#!/bin/sh

# Paciolus Sprint Archiver
# Moves completed sprints from Active Phase in tasks/todo.md to tasks/archive/.
# Safe to run anytime — exits cleanly if nothing to archive.
#
# Usage: sh scripts/archive_sprints.sh
#        sh scripts/archive_sprints.sh --check   (exit 1 if threshold exceeded, no changes)

set -e

TODO="tasks/todo.md"
ARCHIVE_DIR="tasks/archive"
THRESHOLD=5

if [ ! -f "$TODO" ]; then
  echo "ERROR: $TODO not found"
  exit 1
fi

# ── Extract the Active Phase section ──────────────────────────────────
# Find the line number of "## Active Phase" and extract everything after it
# until the next "## " heading or end of file.
ACTIVE_START=$(grep -n '^## Active Phase' "$TODO" | head -1 | cut -d: -f1)

if [ -z "$ACTIVE_START" ]; then
  echo "ERROR: No '## Active Phase' section found in $TODO"
  exit 1
fi

TOTAL_LINES=$(wc -l < "$TODO" | tr -d ' ')

# Find next ## heading after Active Phase (if any)
NEXT_HEADING=$(tail -n +"$((ACTIVE_START + 1))" "$TODO" | grep -n '^## ' | head -1 | cut -d: -f1)

if [ -n "$NEXT_HEADING" ]; then
  ACTIVE_END=$((ACTIVE_START + NEXT_HEADING - 1))
else
  ACTIVE_END=$TOTAL_LINES
fi

# ── Count completed sprints ───────────────────────────────────────────
# A completed sprint heading ends with "— COMPLETE" (or has "**Status:** COMPLETE" on a following line)
COMPLETED_SPRINTS=$(sed -n "${ACTIVE_START},${ACTIVE_END}p" "$TODO" \
  | grep -cE '(— COMPLETE$|\*\*Status:\*\* COMPLETE)' 2>/dev/null || true)
COMPLETED_SPRINTS=$(echo "$COMPLETED_SPRINTS" | tr -d '[:space:]')
COMPLETED_SPRINTS=${COMPLETED_SPRINTS:-0}

echo "Active Phase: $COMPLETED_SPRINTS completed sprint(s) (threshold: $THRESHOLD)"

if [ "$COMPLETED_SPRINTS" -lt "$THRESHOLD" ]; then
  echo "Below threshold — nothing to archive."
  exit 0
fi

# ── Check-only mode ───────────────────────────────────────────────────
if [ "$1" = "--check" ]; then
  echo ""
  echo "ERROR: Archival threshold exceeded ($COMPLETED_SPRINTS >= $THRESHOLD)."
  echo "Run: sh scripts/archive_sprints.sh"
  exit 1
fi

# ── Split the Active Phase into sections ──────────────────────────────
# A section starts at any "### " heading and runs to the next one. A section is archived when its
# heading is "### Sprint N" or "### Sprints N–M" and its block says COMPLETE; every other section stays
# in todo.md, whatever its heading. Lines before the first heading (the plan notes) stay too.
#
# One splitter serves both files, so a section is always in exactly one of them.
ACTIVE_CONTENT=$(sed -n "$((ACTIVE_START + 1)),${ACTIVE_END}p" "$TODO" | tr -d '\r')

split_sections() {  # $1: "archive", "keep" or "headings" (the headings that are archived)
  printf '%s\n' "$ACTIVE_CONTENT" | awk -v mode="$1" '
    function flush() {
      if (!in_section) return
      done_ = heading ~ /^### Sprints? [0-9]+/ && block ~ /(— COMPLETE|\*\*Status:\*\* COMPLETE)/
      if (mode == "headings" && done_) print heading
      if (mode == "archive" && done_) printf "%s\n---\n\n", block
      if (mode == "keep" && !done_) printf "%s", block
    }
    /^### / { flush(); in_section = 1; heading = $0; block = $0 "\n"; next }
    in_section { if (!($0 == "---" && mode == "archive")) block = block $0 "\n"; next }
    mode == "keep" && !/^>/ && !/^[[:space:]]*$/ { print }
    END { flush() }
  '
}

# ── Identify sprint numbers to archive ────────────────────────────────
HEADINGS=$(split_sections headings)

if [ -z "$HEADINGS" ]; then
  echo "No completed sprint numbers found."
  exit 0
fi

SPRINT_NUMBERS=$(printf '%s\n' "$HEADINGS" | sed -E 's/^### Sprints? ([0-9]+)[a-z]?((–|-)([0-9]+))?.*/\1 \4/' | tr ' ' '\n' | grep -E '^[0-9]+$' | sort -n)
FIRST_SPRINT=$(echo "$SPRINT_NUMBERS" | head -1)
LAST_SPRINT=$(echo "$SPRINT_NUMBERS" | tail -1)
ARCHIVE_FILE="$ARCHIVE_DIR/sprints-${FIRST_SPRINT}-${LAST_SPRINT}-details.md"

if [ -e "$ARCHIVE_FILE" ]; then
  echo "ERROR: $ARCHIVE_FILE already exists. Move it aside first; it is not overwritten."
  exit 1
fi

echo "Archiving sprints $FIRST_SPRINT–$LAST_SPRINT to $ARCHIVE_FILE"

# ── Build the archive file ────────────────────────────────────────────
mkdir -p "$ARCHIVE_DIR"

{
  echo "# Sprints ${FIRST_SPRINT}–${LAST_SPRINT} Details"
  echo ""
  echo "> Archived from \`tasks/todo.md\` Active Phase on $(date +%Y-%m-%d)."
  echo ""
  echo "---"
  echo ""
} > "$ARCHIVE_FILE"

split_sections archive >> "$ARCHIVE_FILE"

# ── Remove completed sprint sections from todo.md ─────────────────────
# Build a new todo.md with completed sprint sections removed from Active Phase.
# We keep everything before Active Phase, the Active Phase header + archive notes,
# every section that is not archived, and everything after Active Phase.

TMPFILE=$(mktemp)

# Part 1: Everything before and including the Active Phase header line
head -n "$ACTIVE_START" "$TODO" > "$TMPFILE"

# Part 2: Archive breadcrumb notes ("> Sprints..." lines) that come before the first section
printf '%s\n' "$ACTIVE_CONTENT" | awk '/^### / { exit } /^>/ { print }' >> "$TMPFILE"

# Add the new archive note
echo "> Sprints ${FIRST_SPRINT}–${LAST_SPRINT} archived to \`$ARCHIVE_FILE\`." >> "$TMPFILE"
echo "" >> "$TMPFILE"

# Part 3: Every section that is not archived
split_sections keep >> "$TMPFILE"

# Part 4: Everything after Active Phase
if [ -n "$NEXT_HEADING" ]; then
  tail -n "+$((ACTIVE_END + 1))" "$TODO" >> "$TMPFILE"
fi

# -- Integrity gate ----------------------------------------------------
# Every line of the old todo.md must be in the new one or in the archive. todo.md is replaced only
# after this passes, so nothing can be lost.
LOST=$(awk '
  { sub(/\r$/, "") }
  FILENAME != old { have[$0]++; next }
  $0 !~ /^[[:space:]]*$/ && $0 != "---" && have[$0]-- <= 0 { print }
' old="$TODO" "$TMPFILE" "$ARCHIVE_FILE" "$TODO")

if [ -n "$LOST" ]; then
  echo ""
  echo "ERROR: archive integrity check failed. These lines would be lost:"
  printf '%s\n' "$LOST" | head -20
  echo ""
  echo "$TODO has NOT been modified."
  rm -f "$TMPFILE" "$ARCHIVE_FILE"
  exit 1
fi

echo "Archive written: $ARCHIVE_FILE ($(printf '%s\n' "$HEADINGS" | grep -c .) section(s); every line accounted for)"

mv "$TMPFILE" "$TODO"

echo ""
echo "Updated $TODO — completed sprints removed from Active Phase."
echo "Archive breadcrumb added."
echo ""
echo "Next steps:"
echo "  1. Review $ARCHIVE_FILE"
echo "  2. git add $TODO $ARCHIVE_FILE"
echo "  3. Commit with: fix: archive sprints ${FIRST_SPRINT}–${LAST_SPRINT}"
