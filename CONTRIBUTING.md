# Contributing

This file is about **how** to work on open-garmin-insights: the process, the bar a
change has to clear, and what never enters the repository. It is written for
human contributors and for AI coding agents, because both work here and both
make the same mistakes.

It deliberately repeats nothing. The facts live elsewhere and are linked:

| You want | Read |
|---|---|
| The hard constraints, the commands, where things live | [AGENTS.md](AGENTS.md) |
| What is built right now, and what is known broken | [docs/ai/STATE.md](docs/ai/STATE.md) |
| Mistakes already made here, and what disproved them | [docs/ai/PITFALLS.md](docs/ai/PITFALLS.md) |
| Patterns to follow, with file references | [docs/ai/CONVENTIONS.md](docs/ai/CONVENTIONS.md) |
| How the tests are built and run | [docs/dev/testing.md](docs/dev/testing.md) |
| Everything else | [docs/index.md](docs/index.md) |

Start with `AGENTS.md`. If you read only one thing, read that.

## The shape of a change

1. **Read `docs/ai/STATE.md` first.** It says which milestone is open and what is
   already known to be broken. A change that fixes something already listed is
   welcome; a change that re-reports it is not.
2. **One milestone at a time.** Milestones are finished and tested before the
   next begins, so the application is always in a state where what exists works.
   The list is in [docs/roadmap.md](docs/roadmap.md).
3. **Small and whole.** A change that touches code, its tests and its
   documentation together is easier to review than three that touch one each.
4. **Ask before adding a dependency.** Any package not already in use needs a
   reason and usually an ADR. A frontend dependency must state its gzipped size,
   because the budget is enforced in CI and a build that exceeds it fails.

## Definition of done

A change is not finished until all of this is true. CI checks most of it, and
the rest is on you.

- `uv run ruff check .` and `uv run ruff format --check .` pass.
- The Robot suite passes: `uv run robot --pythonpath tests/libraries --outputdir build/robot --exclude network --exclude llm tests/robot`.
- The frontend passes `npm --prefix frontend run check`, `run lint` and `run test`.
- The built bundle is within budget: `uv run python scripts/check_bundle_budget.py`.
- Generated documentation matches the code: `uv run python scripts/generate_docs.py --check`.
- The documentation site builds with no warning. The Robot suite does this; by hand,
  `uv run python -m sphinx -W --keep-going -b html docs build/docs`. Python 3.13 or later:
  the documentation tools are not installed on 3.12 (ADR 0034).
- **The affected documents are updated in the same commit.** Documentation is
  part of the definition of done, not a follow-up. A user-visible change also
  updates `CHANGELOG.md` and the user guide in **both** languages.
- A new behaviour has a test. A fixed bug has a test that **fails without the
  fix** — see below.

## Tests

The backend test framework is Robot Framework and there is no pytest suite; do
not add one. See [docs/dev/testing.md](docs/dev/testing.md) for how the suites
and keyword libraries are arranged, and
[ADR 0004](docs/adr/0004-robot-framework-for-backend-tests.md) for why.

Two rules that are not about tooling:

- **Watch the test fail before you fix the thing.** A test written after the fix
  and never seen red is a test you are guessing about. Several tests here passed
  against the bug they claimed to catch; each one cost more than it saved.
- **A test that cannot fail is worse than no test**, because it reports success.
  Asserting that a page "reached the list" proves nothing if navigating forward
  reached it too. Say in the test, in a comment, what distinguishes the fixed
  behaviour from the broken one.

## Commits and pull requests

- [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`,
  `docs:`, `test:`, `refactor:`, `chore:`.
- The subject line says what changed. **The body says what you measured**, not
  what you intended. A commit message that explains the symptom, the cause and
  how you know it is fixed is the only documentation that survives.
- Code, comments, commit messages and documentation are in English. The user
  interface is English and Polish.
- A pull request cannot merge with a failing required check: `lint`,
  `test-backend`, `test-frontend`, `budget`.
- If a change was written with AI assistance, say so in the commit trailer. Being
  able to tell which commits were machine-written is useful when something turns
  out to be subtly wrong.

## What never enters the repository

Some of this is enforced by `.gitignore`. None of it is enforced by review alone,
so check `git status` before every commit.

- **Secrets.** No API keys, no tokens, no passwords, not in code, tests, fixtures
  or logs. Keys belong in the OS keyring at runtime and in a git-ignored `.env`
  during development.
- **Real health data.** No real `.fit` files, no databases, no backups. Test
  fixtures are built in memory. This is not a preference: a FIT file carries GPS
  positions, which for most people include their own front door, and a device
  serial number. Stripping is not a workaround — see
  [ADR 0010](docs/adr/0010-sets-and-lengths.md) and the corpus survey in
  `docs/dev/testing.md` for what stripping actually destroys, and why a permissive
  licence on somebody else's recording is not that person's consent.
- **Local agent instruction files.** Anything an agent keeps for itself stays
  out. Everything another contributor or agent needs belongs in `AGENTS.md` and
  `docs/`.
- **Generated output.** The built frontend, `build/`, and anything a script
  produces.

## Decisions that need an ADR

Record a decision in [docs/adr/](docs/adr/) when it is one somebody will later
ask "why is it like this?" about: a dependency, a data format, a security or
privacy trade-off, a platform choice. One decision per file, with context,
decision and consequences.

**An accepted ADR is never edited.** Supersede it with a new one that says what
changed and why. ADR 0006 and
[ADR 0009](docs/adr/0009-sha-1-repository.md) are an example of that pair.

## If you are an AI agent

Everything above applies. These are the additional obligations, and they exist
because an agent can produce a great deal of plausible work quickly, which makes
confident wrongness the main risk rather than slowness.

- **Measure; do not infer.** Run the thing and read the output. Most entries in
  `docs/ai/PITFALLS.md` are a reasonable assumption that happened to be false,
  and several of them looked like they worked. When a document here states a
  fact, it should be one you checked, with the figure beside it.
- **Say which it is.** "Measured" and "inferred" are different words. Writing an
  inference as a measurement is the single failure that has cost this repository
  the most rework.
- **Report what you did not do.** Scope you dropped, a test you could not make
  fail, a check you skipped, a dependency you added without asking — say it
  plainly in the commit or the summary. Silence reads as completion.
- **Do not widen the scope on your own.** Fixing a defect you noticed in passing
  is usually welcome; redesigning what you were not asked about is not. Record
  what you found in `docs/ai/STATE.md` and let a human decide.
- **The user's own data is not yours to move.** Do not copy it out of its
  directory, do not put it in a temporary folder and leave it there, and do not
  send any of it to an external service.
- **Update `docs/ai/STATE.md` at the end of a session**, and add an entry to
  `docs/ai/PITFALLS.md` whenever a wrong assumption caused a bug. Those two files
  are how the next session avoids repeating this one.

## Licence

The project is GPL-3.0-or-later. A contribution is offered under the same
licence. The name "Garmin" is used descriptively; the project is independent and
is not affiliated with or endorsed by Garmin.
