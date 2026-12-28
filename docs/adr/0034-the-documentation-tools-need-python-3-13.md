# 0034 — The documentation tools are installed on Python 3.13 and later only

Status: Accepted (2026-12-28, by the agent on the owner's behalf under "podejmuj sam decyzje")
Date: 2026-12-28

**Decided by the agent, as the owner asked, and theirs to overrule.** Written as a record of its
own because ADR 0026 is accepted and an accepted record is not edited. It changes two of 0026's
consequences: the `docs` group no longer installs on every supported Python, and the site's
build test is skipped on one of them.

## Context

The repository went public on 2026-12-28, GitHub Actions began to run, and GitHub reported two
advisories against the lock file on the first push:

- GHSA-c3cf-rq9c-2hg9 (high): docutils' LaTeX writer, TeX injection through image URIs.
- GHSA-v94f-35v7-v735 (medium): docutils' HTML writers, script through unescaped image alt text.

Both are fixed in docutils 0.23.1. The lock held 0.22.4 **for Python 3.12 only**, because the
newest Sphinx for 3.12, 9.1.1, requires `docutils<0.23`, while Sphinx 9.2.0, which accepts 0.23,
requires Python 3.13. GitHub's own automatic update tried the same upgrade and failed to resolve
it on 3.12. No release of Sphinx for 3.12 accepts the fixed docutils, so on 3.12 the choice is
between the vulnerable version and no Sphinx.

The practical risk was nil: the `docs` group builds this repository's own Markdown and nothing
else, and neither the wheel nor the executable carries it. But an open "high" alert on a public
repository is read by every visitor as a risk in the application, and dismissing it would have
been a judgement each reader has to take on trust.

## Decision

- The `docs` group installs on **Python 3.13 and later only**, with `docutils>=0.23.1` stated
  beside Sphinx, MyST and Furo. On 3.12 it installs nothing. The lock holds docutils 0.23.2 and
  Sphinx 9.2.0, and no other version of either.
- The site's build test in `docs.robot` is **skipped on Python 3.12, by the interpreter's
  version**, not by whether Sphinx happens to be importable. ADR 0026 said a skipped gate gates
  nothing; that stays true for 3.13, where a missing Sphinx still fails the test rather than
  skipping it.
- The other documentation tests, the generated-file check included, run on every version.

## Consequences

- The gate still runs on every push: locally on the default interpreter (3.13 here), and in CI's
  two Python 3.13 backend jobs, on Ubuntu and on Windows. The two 3.12 jobs report it skipped.
- A contributor on Python 3.12 cannot build the site by hand. `AGENTS.md` and `CONTRIBUTING.md`
  say so beside the command.
- ADR 0026 also said the gate was a Robot test because GitHub Actions did not run here. It runs
  now; the test stays where it is, and CI runs it as part of the backend suite.
- When a Sphinx release for 3.12 accepts docutils 0.23.1, or when 3.12 leaves the supported
  versions, this record can be superseded and the marker removed.
