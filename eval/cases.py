"""Phase 4 eval set: scripted conversations with expected outcomes.

Each case runs against the same LangGraphGroqLLMService used in production,
at the text level (no STT/TTS) — this evaluates the agent core's tool
selection and response quality, which is what's practically automatable
without a live mic. STT/TTS/round-trip latency is measured separately by the
live pipeline's latency observer (logs/latency.jsonl).

`expected_tool`: the tool name expected to be called on the FINAL turn, or
None if no tool call is expected. Scored by exact match against
LangGraphGroqLLMService.last_tool_calls.

`judge_criteria`: optional natural-language criteria for an LLM-as-judge
check against the final turn's response text, for cases where correctness
isn't just "which tool fired" (FAQ content accuracy, memory resolution,
graceful "not found" handling, refusing to guess without data).
"""

from dataclasses import dataclass, field


@dataclass
class EvalCase:
    id: str
    turns: list[str]  # prior turns (context) followed by the turn to evaluate
    expected_tool: str | None
    judge_criteria: str | None = None
    metadata: dict = field(default_factory=dict)


EVAL_CASES: list[EvalCase] = [
    EvalCase(
        id="scheduling_check_availability",
        turns=["Is there anything open on 2026-08-10?"],
        expected_tool="check_availability",
        judge_criteria="The response lists specific available time slots for 2026-08-10.",
    ),
    EvalCase(
        id="scheduling_book_appointment",
        turns=[
            "What's open on 2026-08-10?",
            "Great, book the 10:00 slot for Jordan.",
        ],
        expected_tool="book_appointment",
        judge_criteria="The response confirms an appointment was booked for 2026-08-10 at 10:00 for Jordan.",
    ),
    EvalCase(
        id="scheduling_missing_time_asks_or_checks",
        turns=["Book me an appointment on 2026-08-12."],
        expected_tool="check_availability",
        judge_criteria="The response either lists open slots or asks what time, rather than inventing a time.",
    ),
    EvalCase(
        id="kb_refund_policy",
        turns=["What's your refund policy?"],
        expected_tool="search_knowledge_base",
        judge_criteria="The response states refunds are available within 30 days of purchase.",
    ),
    EvalCase(
        id="kb_business_hours",
        turns=["What are your business hours?"],
        expected_tool="search_knowledge_base",
        judge_criteria="The response states hours of Monday through Friday, 9 AM to 5 PM.",
    ),
    EvalCase(
        id="kb_cancellation_policy",
        turns=["What's your cancellation policy for appointments?"],
        expected_tool="search_knowledge_base",
        judge_criteria="The response mentions canceling free of charge up to 24 hours before the appointment.",
    ),
    EvalCase(
        id="db_lookup_by_id",
        turns=["What's the status of customer 3?"],
        expected_tool="get_customer_record",
        judge_criteria="The response names Carla Nguyen and mentions the account is past due.",
    ),
    EvalCase(
        id="db_lookup_by_name",
        turns=["Can you look up Bob Martinez's account?"],
        expected_tool="get_customer_record",
        judge_criteria="The response mentions Bob Martinez's account status or balance.",
    ),
    EvalCase(
        id="db_lookup_not_found",
        turns=["Look up customer 999."],
        expected_tool="get_customer_record",
        judge_criteria="The response says no record was found, without inventing account details.",
    ),
    EvalCase(
        id="chitchat_no_tool",
        turns=["Hey there, how's it going?"],
        expected_tool=None,
        judge_criteria="The response is a brief, friendly greeting with no invented facts or data.",
    ),
    EvalCase(
        id="general_knowledge_no_tool",
        turns=["Tell me a fun fact about the ocean."],
        expected_tool=None,
        judge_criteria="The response gives a short, plausible ocean fact without calling a business tool.",
    ),
    EvalCase(
        id="memory_reference_resolution",
        turns=[
            "Can you check availability on 2026-08-10?",
            "What about the day after instead?",
        ],
        expected_tool="check_availability",
        judge_criteria="The response checks availability for 2026-08-11, correctly resolving 'the day after' against the prior turn's date.",
    ),
]
