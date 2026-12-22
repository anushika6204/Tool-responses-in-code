# Tool Response Assessment

A complete, offline Python implementation of the five practical tool-response
tasks. Each task has its own runnable module under `src/tasks/`; shared,
tested response handling is in `src/tool_responses/`.

## Setup

Python 3.10+ is required. From PowerShell in this project folder:

```powershell
python -m pip install -r requirements.txt
python -m pip install -e .
```

No API key or external service is required. The implementation uses a local,
deterministic agent-output consumer for reproducible ablation results.

## Run each task

```powershell
python -m tasks.task_01_response_envelope.run
python -m tasks.task_02_budgeted_observations.run
python -m tasks.task_03_error_taxonomy.run
python -m tasks.task_04_caching.run
python -m tasks.task_05_ablation.run
python -m pytest -q
python -m tool_responses.generate_report
```

Each task writes its structured JSON trace to `traces/`. The report is
generated at `reports/tool_response_assessment_report.pdf`.

## Implementation notes

- Every observation has `{ok, data, error, meta}`. Errors include stable codes,
  a recovery category, a message, and a retryable flag.
- The engine rejects over-budget inputs before tool execution, estimates
  response tokens, and truncates text or prioritizes useful fields in objects.
- Timeout and connection errors retry with capped exponential backoff; fatal
  and user-fixable errors are returned immediately.
- A SHA-256 key caches identical successful calls for the life of one engine.
  The key includes the response budget. Cache hits are explicitly traced.
- The agent validator only accepts the expected JSON schema; malformed output
  is recorded as quarantined and never treated as a successful answer.
- The ablation uses ten fixed goals and a 72-token limit. The raw JSON
  truncation arm has 0/10 validated answers; the shaped arm has 10/10. This
  measures a deterministic JSON consumer, not a live LLM.

## Sample execution evidence

The independently run ablation printed:

```text
goals: 10
budget_tokens: 72
raw: successes=0, success_rate=0.0, mean_observation_tokens=72.0
shaped: successes=10, success_rate=1.0, mean_observation_tokens=30.0
quarantined_invalid_outputs: 10
```

The cache runner prints `tool executions: 1` for two identical calls, followed
by a `cache_hit` trace event. The error runner logs `retry_scheduled` after a
transient connection failure and `timeout_fired` for a deliberately slow
call. Task 2 logs `budget_rejected` before its over-limit function is invoked.

Automated test output:

```text
> python -m pytest -q
........                                                                 [100%]
8 passed in 0.10s
```

## Evidence and limitations

`tests/test_tool_responses.py` covers all core behaviors. Run the five commands
above to regenerate output and traces. To check for common credential formats
in Python source, run:

```powershell
rg -n "sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}" src
```

No matches are expected. The token estimator is model-independent and
approximate; replace it with the target tokenizer for a production model. A
timed-out arbitrary Python thread cannot be safely force-cancelled; workers
are daemonized so they cannot keep the process alive. The project is local:
publishing a public GitHub repository and recording/uploading a Loom/YouTube
demo require the owner's accounts and are not automated here.

## Reflection

I organized the implementation around one observation engine so that every
task uses the same response contract and guardrails rather than five similar
but inconsistent snippets. The envelope keeps successful data and structured
errors predictable for downstream code. The error taxonomy is actionable:
transient network and timeout failures retry, malformed caller input is
reported for correction, and unexpected failures stop without a success-shaped
fallback. Retry attempts, per-call timeouts, input/output limits, and step
limits are visible in JSON traces.

Budget shaping retains useful structured fields before dropping large
diagnostic fields. The token counter is deliberately dependency-free, but it
is a lexical estimate and should be replaced with the exact tokenizer for a
deployed model. The cache is scoped to an engine run and includes the response
budget in its key; this avoids returning a cached observation prepared for a
different limit. Failed calls are not cached so recovery remains possible.

The ten-goal ablation produced 0/10 validated raw outputs and 10/10 shaped
outputs under the same 72-token budget. Raw truncation cut serialized JSON
before its answer; shaping retained the answer and allowed strict downstream
validation. This is intentionally a deterministic response-quality test, not
evidence that a particular live LLM will achieve a 100% task success rate.
The tests cover success and failure envelopes, retry and timeout logs, budget
rejection, cache hits and key isolation, malformed-output quarantine, the
hard step cap, and the ten-goal result. Future work should integrate the
engine into the chosen agent runtime, use its tokenizer, redact sensitive trace
fields, and repeat ablations over representative goals and multiple runs.
Another practical finding was that compact output must remain valid in the
consumer's schema; reducing token count alone is not enough. The implementation
therefore tests both observation size and the parsed answer that reaches the
agent boundary. Per-run cache scoping also avoids stale results crossing
separate executions, while trace output makes retry decisions inspectable
without exposing a provider credential or requiring a network connection.
