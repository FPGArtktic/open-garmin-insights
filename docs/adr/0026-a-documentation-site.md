# 0026 — A documentation site built from `docs/` with Sphinx and MyST

Status: Accepted (2026-12-27, by the agent on the owner's behalf; see below). Amended by [0034](0034-the-documentation-tools-need-python-3-13.md)
Date: 2026-12-23, revised 2026-12-27

The owner asked for the documentation on Read the Docs ("dokumentacja rtd",
2026-12-23). On 2026-12-27 the owner ruled out a paid plan ("platnego planu nie
bedzie"), which rules out Read the Docs for Business, and told the agent to
decide the open questions itself ("podejmuj sam decyzje"). Making the repository
public was **not** chosen and still needs the owner's explicit yes. So the site
is built and published nowhere, and **the generator, the theme, the acceptance
of this record and every rule in it are the agent's**, not the owner's, who can
overrule any of them.

## Context

`docs/` is plain Markdown with relative links, written to read correctly on
GitHub, and the end-user guide inside it is also bundled with the application
and shown on its Help screen. Until now the rule was "plain Markdown, no site
generator". A site must not change that: it has to be built from the same files,
not from a copy, or the guide a person reads online and the one in their
installed version drift apart.

Looked up on 2026-12-23:

- **Read the Docs Community builds public repositories only**, and carries Read
  the Docs' own advertising. A private repository needs Read the Docs for
  Business, a paid plan. **This repository is private.** Hosting is therefore
  blocked on a choice only the owner can make: make the repository public, pay
  for Business, or build the site in CI and publish it nowhere for now.
- Read the Docs builds from `.readthedocs.yaml` at the repository root and has
  Sphinx and MkDocs as built-in tools; anything else runs through
  `build.commands`, which then owns the whole build.
- **Material for MkDocs**, the usual way to serve Markdown like this, announced
  maintenance mode on 2025-11-05; its own tracker promised critical fixes until
  2026-11-05, which has passed, and its team wrote in February 2026 that Material
  sites will stop working with MkDocs 2.0. Zensical, the same team's successor,
  is new and not a built-in Read the Docs tool.

Measured the same day, in a throwaway environment that added nothing to this
project: Sphinx 9.2.0 with MyST-Parser 5.2.1 and the Furo theme 2025.12.19 built
every file under `docs/` except `docs/ai/`, unmodified and without an error,
into 9.6 MB of HTML. It left 91 warnings, all of two known kinds:

- 75 pages are in no navigation tree, because none exists yet;
- 16 links leave the site: 10 to `docs/ai/`, which is for agents and was left
  out, 5 to files at the repository root (`README`, `AGENTS`, `CONTRIBUTING`,
  `CHANGELOG`), and one to a directory (`adr/`).

Heading anchors had to be enabled for every level (`myst_heading_anchors = 6`):
at three levels, a link GitHub resolves (`api.md#recipes`, a fourth-level
heading) was reported broken.

## Decision

Decided by the agent on 2026-12-27, re-measured that day (below):

- **Sphinx with MyST-Parser** builds the site from `docs/` as it is. Sphinx is
  Read the Docs' own tool, so no `build.commands` are needed, and MyST reads the
  existing Markdown and its relative links without any file being rewritten.
  The theme is **Furo**: plain and readable, with a light and a dark mode.
- These are **development dependencies of the documentation build only**, in
  their own dependency group. The application never imports them, and neither the
  wheel nor the executable carries them.
- The navigation lives in **one file used only by the site**, so the Markdown
  pages themselves carry no Sphinx syntax and still read cleanly on GitHub.
- **`docs/ai/` stays out of the site.** Links into it, and links to files
  outside `docs/` (the README, source files), are rewritten at build time to the
  file on the repository host, **after checking that the file exists**, so a link
  to a file that is gone still fails the build. Such a link only works for a
  reader once the repository is public.
- The navigation is injected into `docs/index.md` at build time, as a hidden
  table of contents, from a list in `docs/conf.py`. `docs/index.md` itself stays
  plain Markdown, the landing page of the site is the same table of contents a
  reader sees on GitHub, and no other file in `docs/` carries Sphinx syntax.
- One site holds both languages: the user guide in `en` and `pl` side by side,
  with the identical structure the structure test already requires. Polish text,
  plural forms and the decimal comma are the guide's own, unchanged.
- The build runs with warnings as errors (`-W --keep-going`), and **no warning
  is suppressed**: a broken link or anchor fails it the way a stale generated
  file already fails the documentation test. **The gate is a Robot test**, in
  `docs.robot`, not a CI job alone: GitHub Actions does not run for this
  repository (no paid plan), so a check that lived only in CI would check
  nothing. The test builds the site into a temporary folder on every default
  run.
- The build reaches no network: no intersphinx, no link checker, no remote
  fonts or scripts. Tests never reach the network, and this build is a test.
- The three packages are a `docs` dependency group installed by a plain
  `uv sync` (`[tool.uv] default-groups`), because a test that needs a package
  the default install leaves out either fails or skips itself, and a skipped
  gate gates nothing.
- **No `.readthedocs.yaml` yet.** Without an account and a public repository it
  cannot be exercised, and an untested configuration is a promise. It is a few
  lines once the owner says the repository may go public.

## Consequences

- **The application never reaches the site.** The Help screen keeps showing the
  guide bundled with the installed version, so it works offline and matches that
  version; the site is for reading before installing, and for contributors. A
  "read online" link, if one is ever added, is a plain link the user opens, and
  hidden in offline mode like every other outbound action.
- No analytics are added by this project. On Read the Docs Community, the
  advertising is Read the Docs' and cannot be removed; on Business it is absent.
- `docs/dev/mcp-tools.md` and the schema listing stay generated and checked in
  CI; the site shows what is committed.
- Three development dependencies, `docs/conf.py` and a test are added. The
  application never imports them; the wheel and the executable do not carry
  them, and the sdist carries `docs/conf.py` only because it carries `docs/`.
- If the owner chooses not to host at all, the same build still checks every
  link on every push, which the plain-Markdown rule never did.
