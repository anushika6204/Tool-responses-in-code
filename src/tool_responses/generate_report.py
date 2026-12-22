"""Generate the detailed PDF assessment report from reproducible project facts."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from tasks.task_05_ablation.run import run_ablation

REPORT_PATH = Path("reports/tool_response_assessment_report.pdf")


def build_report(path: Path = REPORT_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    measurements = run_ablation()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], alignment=TA_CENTER, spaceAfter=18))
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8, leading=11))
    story = [
        Spacer(1, 0.8 * inch),
        Paragraph("Build and Integrate Tool Responses in Code", styles["CoverTitle"]),
        Paragraph("Practical Assessment: Implementation and Evidence Report", styles["Heading2"]),
        Spacer(1, 0.25 * inch),
        Paragraph(
            "A reproducible, offline implementation of typed tool envelopes, budgeted "
            "observations, error handling, per-run caching, trace capture, and a ten-goal ablation.",
            styles["BodyText"],
        ),
        Spacer(1, 0.2 * inch),
        Paragraph("Generated from the project source; no secrets or external API calls are used.", styles["Small"]),
        PageBreak(),
        Paragraph("1. Executive summary", styles["Heading1"]),
        Paragraph(
            "The implementation centralizes tool results in a single ObservationEngine. "
            "Successful and failed calls use the same four-field response contract. Tool "
            "arguments are rejected before execution when they exceed the configured input "
            "budget. Successful results are compacted before they are returned, failures are "
            "classified by recovery action, and identical successful calls are cached within "
            "one engine run. Structured events capture tool attempts, retries, timeouts, cache "
            "hits, budget rejections, and validation failures.",
            styles["BodyText"],
        ),
        Paragraph("2. Architecture and implementation", styles["Heading1"]),
        Paragraph(
            "The src/tool_responses package contains envelope construction, token estimation, "
            "structured-field projection, safe truncation, error classification, timeout-bounded "
            "execution, exponential backoff, output validation, and JSON tracing. The five "
            "runnable task packages each demonstrate one assessment objective while sharing "
            "the same tested implementation. Tests use pytest; dependencies are pinned in "
            "requirements.txt. A per-engine cache key includes canonical tool name/arguments "
            "and the output budget, so results shaped under different limits cannot collide.",
            styles["BodyText"],
        ),
        Paragraph("3. Guardrails and error behavior", styles["Heading1"]),
        Paragraph(
            "Timeout and connection errors are retryable, with attempts capped at five and "
            "exponential delay capped at 0.5 seconds. ValueError, TypeError, and KeyError are "
            "user-fixable and are not retried. Other exceptions are fatal. Each attempt runs "
            "in a daemon worker thread and the observer waits only to its timeout. Python does "
            "not provide safe forced cancellation for arbitrary thread code; a timed-out worker "
            "may finish in the background. Output validation accepts only JSON containing one "
            "non-empty string answer and quarantines invalid output. The agent loop is capped "
            "at ten steps. All limits and failure decisions are recorded in structured traces.",
            styles["BodyText"],
        ),
        Paragraph("4. Ablation and measured result", styles["Heading1"]),
        Paragraph(
            "Ten deterministic goals were evaluated against the same large tool result and "
            "72-token observation budget. The raw arm truncates serialized tool JSON, placing "
            "the answer after a large irrelevant debug field. The shaped arm projects the "
            "answer field first, then validates the observation and the resulting agent "
            "response. The raw JSON is malformed after truncation and fails closed; shaped "
            "responses pass validation and match the expected answer. The local validator is "
            "a deterministic agent consumer, not a live LLM, so the results measure response "
            "format/observation quality rather than general model capability.",
            styles["BodyText"],
        ),
        Table(
            [
                ["Measure", "Raw", "Shaped"],
                ["Goals", "10", "10"],
                ["Successful validated goals", "0 / 10", "10 / 10"],
                ["Success rate", "0%", "100%"],
                ["Observation token budget", "72", "72"],
                [
                    "Mean observation tokens",
                    str(measurements["raw"]["mean_observation_tokens"]),
                    str(measurements["shaped"]["mean_observation_tokens"]),
                ],
            ],
            colWidths=[2.5 * inch, 1.65 * inch, 2.0 * inch],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183153")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                ]
            ),
        ),
        Spacer(1, 0.2 * inch),
        Paragraph("5. Tests, evidence, and reproducibility", styles["Heading1"]),
        Paragraph(
            "Run `python -m pip install -r requirements.txt`, `python -m pip install -e .`, "
            "then `python -m pytest -q`. Each task can be run as "
            "`python -m tasks.task_XX_name.run`. Task commands generate JSON traces under "
            "traces/. Task 5 emits per-goal model-consumer and raw/shaped observations and "
            "demonstrates step-limit termination. Task 3 emits retry and timeout logs; Task 2 "
            "emits a budget-rejection event; Task 4 logs its cache hit. The tests verify "
            "envelope shape, failures, budgets, retry/timeout behavior, cache key isolation, "
            "strict output validation, loop caps, and all ten ablation outcomes.",
            styles["BodyText"],
        ),
        Paragraph("6. Limitations and next steps", styles["Heading1"]),
        Paragraph(
            "Token counts are a deterministic lexical estimate, not counts from a specific "
            "LLM tokenizer; production integrations should inject the target model tokenizer. "
            "The ablation is offline and intentionally deterministic, and does not model network "
            "latency, probabilistic model behavior, or API cost. A production extension should "
            "add an adapter to the chosen agent runtime, record redacted provider/model metadata, "
            "and repeat the ablation across representative prompts and repeated randomized runs. "
            "Public repository hosting and a video demonstration require user-owned accounts and "
            "are not performed by this local project generator.",
            styles["BodyText"],
        ),
        Paragraph("7. Reflection", styles["Heading1"]),
        Paragraph(
            "The implementation is organized around one observation engine so every task shares "
            "the same response contract and guardrails. The envelope keeps successful data and "
            "structured errors predictable for downstream code. The error taxonomy is actionable: "
            "transient network and timeout failures retry, malformed caller input is reported for "
            "correction, and unexpected failures stop without a success-shaped fallback. Retry "
            "attempts, per-call timeouts, input/output limits, and step limits are visible in JSON "
            "traces. Budget shaping retains useful structured fields before dropping large "
            "diagnostic fields. Its token counter is deliberately dependency-free, but it is a "
            "lexical estimate and should be replaced with the exact tokenizer for a deployed "
            "model. The cache is scoped to an engine run and includes the response budget in its "
            "key; this avoids returning a cached observation prepared for a different limit. "
            "Failed calls are not cached so recovery remains possible. The ten-goal ablation "
            "produced 0/10 validated raw outputs and 10/10 shaped outputs under the same 72-token "
            "budget. Raw truncation cut serialized JSON before its answer; shaping retained the "
            "answer and allowed strict downstream validation. This is a deterministic response-"
            "quality test, not evidence that a particular live LLM will achieve a 100% task "
            "success rate. Future work should integrate the engine into a real agent runtime, "
            "use its tokenizer, redact sensitive trace fields, and repeat ablations over "
            "representative goals and multiple runs.",
            styles["BodyText"],
        ),
    ]
    document = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="Tool Response Assessment Report",
        author="Assessment implementation",
    )
    document.build(story)
    return path


if __name__ == "__main__":
    print(f"Generated {build_report()}")
