# 0022 — The built-in assistant: one loop over the MCP server's own tools

Status: Proposed
Date: 2026-12-22

Written by the agent for milestone 5. Nothing in it has been put to the owner,
so it is proposed, not accepted.

## Context

The brief asks for an Assistant screen with two backends -- the Claude API and an
OpenAI-compatible endpoint on this computer -- both calling "the same tool
functions through the tool-calling loop in `llm/backends.py`". It also says:

- every rule that matters is enforced in the tool contract, because external MCP
  clients never see the built-in prompt;
- the fixed system prompt lives in `llm/prompts.py`, is versioned, is
  parameterised with the UI language, the units and today's date, takes optional
  additional instructions that cannot replace it, and can be read in Settings;
- API keys go to the OS keyring;
- in offline mode the Claude backend is disabled and a local endpoint must be on
  a loopback address;
- the assistant is never on the critical path, and the SDKs are imported lazily.

Facts measured on this machine before deciding, rather than assumed:

- **Both SDKs speak `httpx2`, not `httpx`**: `anthropic` 2.22.0 and `openai`
  3.73.0 each subclass `httpx2.Client`, and refuse a client from the other
  library. `http.py`'s client could therefore not simply be lent to them.
- **They report the offline guard differently.** Raised in a request hook, the
  guard's `OfflineModeError` comes out of `anthropic` wrapped as an
  `APIConnectionError` -- after the SDK has retried it three times with back-off
  -- and out of `openai` unwrapped, after one attempt.
- **`MCPServer.call_tool` runs a synchronous tool in an AnyIO worker thread**,
  so a tool called in-process gets a database cursor of its own, as it does when
  an external client calls it.
- **`mcp` itself imports `httpx2`** at start-up, so only `anthropic` and `openai`
  can be kept out of start-up.
- **The `anthropic` SDK reads `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`,
  `ANTHROPIC_BASE_URL` and a signed-in profile** when it is not given values
  explicitly.

## Decision

1. **The tools are the MCP server's own, called in-process.** `llm/toolbox.py`
   asks `MCPServer.list_tools()` for the names, descriptions and schemas and
   calls `MCPServer.call_tool()`, which validates the arguments and runs the
   function. There is no second list and no second path past a check. Calls in
   one reply run **one after another**, because two `query_sql` calls at once
   would meet that tool's own lock.

2. **One loop, two thin providers.** `llm/backends.py` runs the turn;
   `llm/claude.py` (the `anthropic` SDK) and `llm/local.py` (the `openai` SDK)
   only translate their wire format into a reply's text, its tool calls and why
   it stopped. A turn makes at most 8 requests. A tool result is cut at 24 000
   characters with a note saying so. Arguments a local model wrote as broken
   JSON, an unknown tool and a tool that refuses all go back to the model as
   error results, not as a server error.

3. **The SDKs get a client of their own class carrying the same guard.**
   `HttpClient.sdk_client()` builds an `httpx2` client from the class the caller
   passes -- so `http.py` never imports `httpx2` itself -- with the offline guard
   as a request hook (redirects included), `trust_env` off while offline, and a
   transport the test suite can replace. It is built per turn, because
   `trust_env` is fixed when a client is made. The address is also checked
   before the SDK is called, so a refusal is immediate rather than retried.

4. **The Claude backend is refused in offline mode three times over**: by the
   settings, before the keyring is read; by the client's own mode, before the
   SDK is asked; and by the guard on every request. Each is tested on its own.

5. **Everything the Claude SDK would find by itself is overridden.** The key is
   passed explicitly from the keyring, the address is fixed, and a missing key is
   a refusal with no request made, even when `ANTHROPIC_API_KEY` is set. The key
   is stored under its own keyring account and has no fallback store, exactly as
   the backup password (ADR 0014).

6. **Nothing the model is free to vary is sent.** No `thinking`, sampling or
   forced `tool_choice` parameter, because the model is the person's choice and
   each of those is refused by some model. A reply's content is appended
   **unchanged** -- newer models' thinking blocks can be read back only by them
   and only intact -- so a conversation is append-only, and a turn that fails is
   removed whole.

7. **No server-side refusal fallback.** A refusal is reported as `refused`
   rather than answered by a model the person did not choose.

8. **Conversations live in memory only.** No table, no migration, nothing for a
   backup or an export to carry, and nothing on disk for a conversation about
   someone's health to outlive the application in. At most 20 are kept. A
   conversation is tied to the backend and model it started with; changing
   either, or restarting the application, ends it, and the screen says so.

9. **One request per turn, no streaming.** A turn is a `POST` that returns the
   answer and the tool calls made, so the screen can show what was read. The
   endpoints are plain `def`s, so a slow model holds a worker thread, never the
   event loop. A local model may take minutes on its first request while it
   loads, so the local read timeout is 600 s.

10. **Two model settings, not one.** `llm_model` stays the local model and a new
    `claude_model` holds Claude's, so choosing either never erases the other;
    `llm_backend` says which one is in use.

## Alternatives rejected

- **Calling the tool functions directly**, without the MCP server: a second
  dispatch table to keep in step, and a call that would skip the argument
  validation an external client gets.
- **Raw HTTP instead of the SDKs.** The stack table names both SDKs, and raw HTTP
  would mean reimplementing retries, error classes and the wire types.
- **Streaming the answer** (server-sent events): a second long-lived stream
  beside the job stream, for a turn whose useful output arrives at the end
  anyway when tools are called. Possible later without changing the loop.
- **Storing conversations in the database**: a new table, a migration and health
  data in every backup and every plain export, for a feature nobody asked to
  keep history for.
- **The SDK's tool runner**: a beta helper, and it would call the tools itself
  rather than through `MCPServer.call_tool`.

## Consequences

- An external MCP client and the Assistant screen are held to one contract,
  because they reach one server.
- With the Claude backend, **tool results leave the computer**: the person's
  own figures, and `query_sql` rows, but no GPS position, which no tool returns
  (ADR 0021). The privacy chapter of the user guide says so.
- A restart loses every conversation. That is stated on the screen and in the
  guide rather than hidden.
- Whether a given local model can call tools at all is not known until the `llm`
  conformance suite (milestone 8) has been run against it; until then Settings
  shows every model as unmeasured.
