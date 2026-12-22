#!/bin/sh

# Paciolus Sprint Push Verifier (npm run sprint:verify)
#
# Checks that the remote branch contains the current commit. It fetches first,
# so the answer comes from the remote, not from a possibly stale local
# remote-tracking reference. It does not check deployment: verify the deployed
# commit separately (docs/sprint-close-checklist.md).
#
# Exit codes: 0 = the remote branch contains HEAD; 1 = anything else
# (unpushed commits, detached HEAD, no upstream, or any failed Git command).

fail() {
  echo "sprint:verify FAILED: $1" >&2
  exit 1
}

git rev-parse --git-dir >/dev/null 2>&1 \
  || fail "not inside a Git repository (or Git is not available)."

BRANCH=$(git symbolic-ref --quiet --short HEAD 2>/dev/null) \
  || fail "HEAD is detached. Check out the sprint branch, then run this again."

REMOTE=$(git config --get "branch.${BRANCH}.remote" 2>/dev/null) \
  || fail "branch '${BRANCH}' has no upstream. Push it with: git push -u origin ${BRANCH}"
MERGE_REF=$(git config --get "branch.${BRANCH}.merge" 2>/dev/null) \
  || fail "branch '${BRANCH}' has no upstream. Push it with: git push -u origin ${BRANCH}"

if [ "$REMOTE" = "." ]; then
  fail "branch '${BRANCH}' tracks a local branch (${MERGE_REF}), not a remote."
fi

HEAD_SHA=$(git rev-parse --verify --quiet "HEAD^{commit}" 2>/dev/null) \
  || fail "could not read the HEAD commit."

# Fetch the upstream branch itself; the result lands in FETCH_HEAD.
git fetch --quiet --no-tags "$REMOTE" "$MERGE_REF" \
  || fail "git fetch ${REMOTE} ${MERGE_REF} failed. The remote state is unknown."

REMOTE_SHA=$(git rev-parse --verify --quiet "FETCH_HEAD^{commit}" 2>/dev/null) \
  || fail "could not read the fetched commit for ${REMOTE} ${MERGE_REF}."

git merge-base --is-ancestor "$HEAD_SHA" "$REMOTE_SHA"
STATUS=$?

if [ "$STATUS" -eq 1 ]; then
  echo "sprint:verify FAILED: ${REMOTE} ${MERGE_REF} does not contain HEAD (${HEAD_SHA})." >&2
  echo "Unpushed commits:" >&2
  git log --oneline "${REMOTE_SHA}..${HEAD_SHA}" >&2
  echo "" >&2
  echo "Run: git push ${REMOTE} ${BRANCH}" >&2
  exit 1
elif [ "$STATUS" -ne 0 ]; then
  fail "git merge-base failed (exit ${STATUS}). The comparison did not run."
fi

echo "Branch ${BRANCH}, HEAD ${HEAD_SHA}, remote ${REMOTE} ${MERGE_REF} at ${REMOTE_SHA}."
echo "The remote branch contains the reviewed commit. Deployment status has not been checked."
exit 0
