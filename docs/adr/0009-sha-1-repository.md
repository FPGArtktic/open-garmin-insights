# 0009. The repository is SHA-1, and the workflows check out normally again

Status: Accepted

Supersedes: [0006](0006-sha-256-repository.md)

Date: 2026-12-18

## Context

[ADR 0006](0006-sha-256-repository.md) kept the repository on SHA-256 object ids
and worked around `actions/checkout`, which cannot read such a repository, by
checking out with four lines of git in each of nine jobs. It recorded the
alternative — replaying the history into a SHA-1 repository — as the better
long-term answer, and said the cost stays low while the project is young and
private.

The project owner chose that alternative the same day: nobody had cloned the
repository, so the only thing lost is the commit ids.

The reason the repository was SHA-256 in the first place was never established.
It was not a choice: the original GitHub repository already advertised
`object-format=sha256` before the first successful push, and git refuses to push
a SHA-1 history into such a repository. A freshly created repository on the same
account advertises `object-format=sha1`, so whatever produced the first one did
not repeat.

## Decision

Move to SHA-1 and restore `actions/checkout@v5` in all nine jobs.

The history was replayed rather than converted, because git has no in-place
conversion and no interoperability layer. Each of the eleven commits was
reconstructed from its own tree, with its original message, author, committer and
both dates.

The GitHub repository could not change format, so the old one was **renamed** to
`open-garmin-insights-sha256-archive` rather than deleted, and a new repository
took the original name. Nothing was destroyed in order to do this.

Verified before the old repository was set aside, in full rather than at HEAD:

| Check | Result |
|---|---|
| Every file's path, mode and content, in all 11 commits | identical |
| All 11 commit messages, byte for byte | identical |
| Author, email, author date, committer, committer date | identical |
| Working tree after swapping the git directory | clean |
| `.gitignore` still covering the local-only files | yes |
| Object format, local and remote | `sha1` |

Only the commit ids differ. `ed6a1ce` is now `d8f93c1`, and so on.

## Consequences

- Every third-party action works normally, and the nine duplicated checkout
  blocks are gone.
- **Commit ids changed.** Any link to a commit of the old repository points at
  the archive, not at this one. No release, tag or external reference existed, so
  nothing else had to be updated.
- The old repository was renamed rather than deleted only so that nothing was
  destroyed while the move was being verified. It holds the sole copy of the old
  commit ids, and the owner asked for it to be deleted once the new repository
  was confirmed complete, which it was: a fresh clone from GitHub matched every
  commit id, every tree and every message.
- A clone needs no particular git version any more.
- If a SHA-256 repository is ever wanted again, ADR 0006 records what breaks and
  how it was worked around.
