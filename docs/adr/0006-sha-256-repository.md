# 0006. The repository uses SHA-256 object ids, so the workflows check out by hand

Status: Superseded by [0009](0009-sha-1-repository.md)

Date: 2026-12-18

> The repository moved to SHA-1 on the same day it was written, and
> `actions/checkout` is in use again. Everything below describes what was true
> while the repository was SHA-256, and is kept because it records what breaks
> and how it was worked around.

## Context

This repository stores git objects as SHA-256, not SHA-1. That was not a design
choice: the GitHub repository was created that way, and git refuses to push a
SHA-1 history into it ("the receiving end does not support this repository's
hash algorithm"). Git has no in-place conversion between the two, and no
interoperability layer, so the local clone has to match the remote.

`actions/checkout` cannot read such a repository. It does not clone; it runs
`git init`, adds a remote and fetches the commit by id. `git init` creates a
SHA-1 repository unless told otherwise, and a SHA-1 repository cannot resolve a
64-character object id, so it treats it as a branch name and fails:

```
fatal: couldn't find remote ref a2f75d95c3a893ad72a30e3721d2306b1b447942e2845162599753885c8375f4
```

Every job of the first CI run failed this way, before a single test ran.

Reproduced outside CI, which is what distinguishes the cause from a guess:

| Command | Result |
|---|---|
| `git clone <url>` | works; the format is negotiated with the server |
| `git init` + `git fetch origin <id>` | fails, exactly as above |
| `git init --object-format=sha256` + `git fetch origin <id>` | works |

## Decision

Keep the repository as SHA-256 and replace `actions/checkout` with four lines of
git in every job:

```yaml
git init --quiet --object-format=sha256 .
git remote add origin "${{ github.server_url }}/${{ github.repository }}.git"
git -c http.extraheader="AUTHORIZATION: basic $(... github.token ...)" \
  fetch --quiet --depth=1 origin "${{ github.sha }}"
git checkout --quiet FETCH_HEAD
```

It runs under `shell: bash`, which the Windows runners have as well,
and it uses the automatic `GITHUB_TOKEN` with the `contents: read` permission
the workflows already declare.

The alternative was to move the project to a SHA-1 repository. That means
replaying the history into a new repository and pushing it to a newly created
GitHub repository, because an existing one cannot change format. Every commit id
changes. It is the better long-term answer if third-party actions keep breaking,
and the cost stays low while the project is young and private, so it is recorded
here as the fallback rather than dismissed.

## Consequences

- The checkout is a shallow, single-commit fetch, like the action's default.
  A job that needs history must deepen it itself.
- The four lines are repeated in nine jobs. A local composite action cannot
  remove the duplication, because using one requires the repository to be
  checked out already.
- Other actions that resolve commit ids may fail the same way. The ones in use
  (`setup-uv`, `setup-node`, `upload-artifact`, `download-artifact`,
  `softprops/action-gh-release`) do not: they never touch the object store.
- Anyone cloning the repository needs a git new enough to support SHA-256.
  `git clone` negotiates the format with the server, so no extra flag is needed,
  and it worked on git 2.56.1 here. The oldest version that works was not
  established; a git too old to know the format cannot read the repository at
  all.
- If the fallback is ever taken, this ADR is superseded rather than edited.
