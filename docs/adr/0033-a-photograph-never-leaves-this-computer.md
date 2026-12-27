# 0033 — A photograph of a meal never leaves this computer

Status: Accepted (2026-12-27, by the agent on the owner's behalf under "podejmuj sam decyzje")
Date: 2026-12-27

**Decided by the agent, as the owner asked, and theirs to overrule.** Written as a record of its
own because ADR 0015 was already accepted when this was decided, and an accepted record is not
edited.

## Context

The brief allowed the Claude backend to read a photograph of a meal **only** behind an explicit,
per-use choice that says the photograph leaves the computer, and never in offline mode. As built
(ADR 0015, "As built, 2026-12-23"), the application is stricter: a photograph goes only to an
endpoint on a loopback address, in either mode, so a model elsewhere on the person's own network
is refused too. The per-use choice was left unbuilt as the owner's question. On 2026-12-27 the
owner asked the agent to decide such questions.

## Decision

Neither is built: no per-use choice for Claude, and no model on another machine, the home
network included. A photograph of a meal is sent only to a model on this computer.

- **The owner asked for a local model.** The request of 2026-12-21 was a photograph read by a
  local model, with every figure correctable. Sending the picture elsewhere is a different
  feature, not an option of this one.
- **A photograph of a plate is a photograph of a kitchen**, and sometimes of a family. It is
  the most personal thing the application handles that is not already on the watch.
- **A confirmation asked before every photograph soon stops being read.** A rule that depends
  on the person reading the same warning every time is weaker than one that holds by itself.
- **A local model is enough to be useful.** Every model in the measurements
  ([local-models.md](../dev/local-models.md)) ran on this computer, four of them with
  photographs. A person who wants a bigger model can run one here.

## Consequences

- The address rule stays as built: the endpoint, the request and the client's guard each
  refuse an address that is not loopback (`photo_api.robot`).
- The brief's per-use option is withdrawn there. Reopening it needs a new record that
  supersedes this one.
- The Claude backend is still offered for the text assistant, where the person types what
  leaves the computer.
