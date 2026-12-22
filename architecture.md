# Architecture

## Overview

The project is a dependency-light Python package. Five task modules under
`src/tasks/` are independently runnable; all share the tested implementation
under `src/tool_responses/`. No external model or credentials are required.

```text
task runner
  -> ObservationEngine.observe(tool name, args, callable, limits)
       -> validate argument and input token budget
       -> canonical SHA-256 per-run cache lookup
       -> bounded daemon-thread call with per-attempt timeout
       -> retry transient errors with capped exponential backoff
       -> classify failure as retryable / fatal / user-fixable
       -> shape successful data within an estimated token budget
       -> return {ok, data, error, meta}
       -> append structured events to TraceRecorder
```

## Components

- `src/tool_responses/core.py`: response envelopes, error classification,
  invocation timeout, retry policy, per-engine cache, and input/output limits.
- `src/tool_responses/shaping.py`: deterministic token estimate, text truncation,
  and structured-field projection that prioritizes `summary`, `answer`, and
  `result`.
- `src/tool_responses/agent.py`: hard-capped step runner and strict JSON output
  validation. Invalid output is rejected/quarantined, not passed downstream.
- `src/tool_responses/tracing.py`: in-memory structured event collection and
  JSON trace serialization.
- `src/tasks/task_01_...` through `task_05_...`: independently runnable task
  demonstrations.
- `tests/`: automated tests for response shape, failure classification,
  budgeting, retries, timeout, cache, output validation, step caps, and ablation.
- `traces/`: generated JSON event evidence.

## Contracts and safeguards

Every tool observation has the keys `ok`, `data`, `error`, and `meta`.
Successful results have `error: null`; failed results have `data: null` and a
machine-readable error containing code, kind, message, and retryability.
Input over-budget calls are rejected before invoking the tool. Output shaping
uses a deterministic word/punctuation estimate rather than a model tokenizer;
this is an explicit, replaceable approximation. Retryable failures are
`TimeoutError` and `ConnectionError`; retries are capped at five attempts.
Each attempt has a timeout. The timed-out worker is daemonized and cannot hold
the process open, though Python cannot forcibly cancel arbitrary running
thread code.

The cache is scoped to an `ObservationEngine` instance, which represents one
run. Its key includes tool name, canonicalized arguments, and output budget;
different shaping limits cannot accidentally reuse an incompatible result.
Errors are not cached.

## Ablation interpretation

The ten-goal ablation compares raw JSON truncated at a fixed token budget with
the actual structured observation shaper. A local strict JSON validator acts
as the deterministic agent-output consumer, so results are reproducible and
require no API key. This isolates response quality and validation effects; it
does not claim to measure a live LLM's success rate. The demo emits per-goal
model-consumer and tool-observation trace events and quarantines malformed raw
outputs.

## Run and verify

```powershell
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pytest -q
python -m tasks.task_05_ablation.run
python -m tool_responses.generate_report
```

Run any other demonstration by replacing `task_05_ablation` with one of
`task_01_response_envelope`, `task_02_budgeted_observations`,
`task_03_error_taxonomy`, or `task_04_caching`.
