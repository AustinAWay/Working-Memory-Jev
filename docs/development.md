# Developer guide

This guide describes the source tree and verification workflow. Start with the [README](../README.md) for installation and server-side key setup, and [architecture](architecture.md) for the model's boundaries.

## Runtime and dependencies

Use Python 3.12 or newer and a recent Node.js release; Node 22 is the tested development baseline. `requirements.lock` pins the Python environment, including pytest and the English spaCy model. `web/package-lock.json` pins the browser build/test dependencies. The app has no database requirement.

From the repository root, a manual environment setup is:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
cd web
npm ci
npm run build
cd ..
```

On macOS, `Setup.command` installs the locked dependencies and rebuilds the interface, including when a previous build exists. It uses `uv` when available, otherwise Python's virtual environment support. `Start.command` launches the local server. After changing frontend files, rerun setup or run a new production build explicitly.

## Source map

```text
backend/
  server.py                   Loopback API, input constraints, disconnect cleanup
  extraction.py               English source occurrences and reading boundaries
  prompts.py                  Primary Jev choices and prompt revision
  jev.py                      Fixed provider endpoint, validation, bounded retries
  analysis.py                 Multi-phase orchestration, flags, usage aggregation
  memory.py                   Primary grouping and coordination decisions
  semantic_connections.py     Direct relationship proposals and classification
  connection_confirmation.py  Independent checks before drawing lines
  relational_memory.py        Additional relationships versus existing groups
  relational_confirmation.py  Checks of complete bindings and coverage
  relational_repair.py        One source-based correction pass
  relational_review.py        Accounting lifecycle, correction history, renewed proofs
  reading_trace.py            Original source trace and strict audit transitions
web/
  src/App.jsx                 Interface composition and scenario controls
  src/lib/                    Source validation, scoring, traces, layout, exports
  tests/                      Node test suite and synthetic/live regression fixtures
tests/                        Python unit and integration suite
docs/                         Current guides and labeled historical evaluations
requirements.lock             Pinned Python packages and parser model
pyproject.toml                Python metadata and pytest configuration
run.py                        Loopback launcher and optional browser opening
```

The public static server exposes only the built page and `/assets`. Source files and documentation are repository artifacts, not HTTP file-browsing endpoints.

## Run locally

After configuring the server-side key as described in the README:

```sh
.venv/bin/python run.py --no-browser
```

Open `http://127.0.0.1:8765`. Keep the foreground server running. Restart it after backend changes; the default launcher does not enable automatic reload. If a Passage instance is already running, the launcher recognizes it rather than starting a second instance on the same port.

For a separate development instance, an explicit loopback port is possible:

```sh
.venv/bin/python -m uvicorn backend.server:app --host 127.0.0.1 --port 8766 --no-access-log
```

Use its own URL when testing, and avoid confusing a rebuilt interface with an old backend process. `npm run dev` starts Vite for frontend development, but the app's mutation-origin protection is deliberately strict. The production build served by FastAPI is the supported end-to-end workflow; do not weaken origin checks merely to bypass a development proxy mismatch.

## Automated verification without a real key

The normal suites use mock transports, monkeypatched analysis clients, and checked fixtures. They do not need a working Jev credential or intentionally make paid provider calls. Dependency installation requires network access unless already cached; parser tests need the installed English model.

```sh
.venv/bin/python -m pytest -q
cd web
npm test
npm run build
```

The release preceding repository publication recorded **316 backend tests and 215 frontend tests passing**; the 2026-09-21 changes recorded **348 and 220**. These are historical checkpoints, not a substitute for running the current checkout. The actual current test output is authoritative.

Live accuracy work should follow the pattern in the [2026-09-21 benchmark record](evaluation/2026-09-21-live-benchmark.md): run every case twice, score the rubric, and report stability and cost alongside accuracy. Python needs to be 3.12 or newer; on a Mac without one, `uv venv --python 3.12 .venv` followed by `uv pip install --python .venv/bin/python -r requirements.lock` works (a uv-created venv has no `pip`, so use `uv pip` for later installs too). The system `python3` on macOS is 3.9 and will install the lock file but fail every request.

Useful focused runs from the repository root:

```sh
.venv/bin/python -m pytest -q tests/test_jev.py tests/test_service_recovery.py
.venv/bin/python -m pytest -q tests/test_relational_memory.py tests/test_relational_confirmation.py tests/test_relational_recovery.py
.venv/bin/python -m pytest -q tests/test_extraction.py tests/test_dense_prompts.py tests/test_cancellation.py
cd web
node --test tests/provisional-estimates.test.js tests/relational-memory.test.js tests/relation-trace.test.js
```

Do not replace expected failures with unconditional sample data. A regression fixture may contain a sanitized prior live response, but a fresh user analysis must still go through the real server and provider.

### What deserves a regression test

- A source span must match its exact original substring, including supplementary Unicode characters.
- Repeated words must not establish referent identity or draw an unsupported line.
- Distinct participants and values must remain distinct bindings when the task requires them together.
- A pending condition must remain available during its consequent; a completed irrelevant condition may be released afterward.
- Group membership and line count must not each add another duplicate relationship unit.
- Missing or corrupt primary grouping must not become zero or a usable automatic count.
- Unresolved supplementary accounting must preserve a provisional primary estimate, retain review flags, and lower confidence.
- Corrections, merges, splits, removals, and exports must agree on the current scenario count and source ownership.
- Aborting an analysis must clean up outstanding requests and release concurrency capacity.

Prefer observable contract and source-integrity checks over tests that restate an implementation's internal steps. The suites establish software behavior, not true student working-memory demand.

## Optional live evaluation

Live evaluation is a separate, deliberate activity. It uses the configured server key, sends the chosen passage and learner context to TypeSafe, may create many provider requests, and may incur charges. It is not part of normal unit tests or an automatic CI requirement. Do not put the owner's key into CI to make this convenient.

Use the [API request example](api.md#analyze-a-passage) against a running loopback server. Start with authored synthetic passages, record the exact goal/knowledge/grade/presentation, and preserve the response's prompt version, parser version, usage, and uncertainty. Inspect `More → Analysis details` in the UI to confirm model and request counts. The health endpoint alone does not verify the credential.

A useful evaluation procedure is:

1. Freeze case text and expected structural behavior before changing prompts. Do not claim a guessed exact slot total is measured ground truth.
2. Include both positive and negative controls: familiar operation, new binding, two distinct assignments, pending condition, unrelated completed step, repeated vocabulary, and ambiguous reference.
3. Run the same cases before and after a change. Record all failures and unavailable outputs, not just attractive examples.
4. Keep additional cases unseen until after the change. Once inspected or used for tuning, label them reused rather than fresh evidence.
5. Separately report source coverage, semantic correctness, score availability, UI consistency, latency, and provider requests. Improving one does not establish the others.
6. Review saved text before committing. Use synthetic source passages and remove private learner content, credentials, headers, provider account identifiers, and local filesystem details.

The existing [evaluation history](relational-verification.md) includes semantic failures that survived software checks. [Provisional estimates](provisional-estimates.md) documents the later availability repair. A student study and calibrated outcome measures would be needed for stronger accuracy claims.

## Safely change prompts or scoring

Primary prompt revision lives in `backend/prompts.py` as `PROMPT_VERSION`; the selected revision is `passage-2026-09-21.2`. The frontend score method is separately versioned as `relational-provisional-counts-v2`. A frontend availability fix does not imply the Jev prompt changed.

Treat the backend and browser schemas as one contract. Update tests and validators together when changing question options, group decisions, proof references, relationship units, or exports. The frontend recognizes the dated `passage-<YYYY-MM-DD>.<revision>` families: `2026-09-17` revisions 11 and above require the relationship envelope, revisions 13 and above require confirmation metadata, and every later-dated family (such as `passage-2026-09-21.2`) requires both. A differently shaped name needs an explicit compatibility decision rather than accidentally bypassing these checks.

Preserve these invariants:

- Every requested provider answer is validated or explicitly unavailable; unknown is never silently converted to “none.”
- Coverage limits and bounded candidate pools remain visible.
- The primary groups, accepted extra units, and complete-audit status stay separate.
- A line requires supported semantic classification and a separate source confirmation.
- One lexical occurrence belongs to only one primary group; reusable relationship evidence is not duplicate lexical ownership.
- Comparison capacity remains 1–5 and does not influence semantic predictions.
- Usage omissions remain `null`, and credentials never enter browser payloads or logs.

After meaningful changes, run appropriate regressions, the full relevant suite, and a production build. Test the page in a real browser: analyze a passage, select source spans, inspect drawn paths, edit groupings, vary capacity, export, cancel a running request, and check a narrow viewport. Preserve source text and context during this process so the result is reproducible.

## Troubleshooting

| Symptom | First check |
|---|---|
| `missing_key` | Server configuration and process restart; never paste the key into browser code |
| `missing_parser` | Install the locked parser package in the same environment used to launch the server |
| Provider rejects authentication | Verify the account/key through the provider; health readiness alone is insufficient |
| Gray step or unavailable average | Inspect primary `memory.assessable`, unavailable decisions, and coverage warnings before assuming no API call occurred |
| Provisional estimate / Low confidence | Inspect unresolved supplementary accounting; valid primary Jev groups still contribute |
| No connection line | Check whether a proposed pair passed both classification and confirmation; a shared group is insufficient |
| Old behavior after an edit | Rebuild `web/dist` and restart the intended backend process |
| Long or dense request fails | Inspect the context-limit or timeout code; shorten the section without silently dropping candidates |
| Reported cost unavailable | Provider usage was incomplete; do not display unknown usage as free |

See the [local API error table](api.md#errors) for specific codes. Provider exceptions and wire bodies are intentionally not returned to the browser because they may contain sensitive information.
