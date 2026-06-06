from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from statistics import mean
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import AzureChatOpenAI

from chatbot.graph import build_graph
from chatbot.tests.llm_test_cases import TEST_CASES


load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "database" / "ecommerce.db"
MARKDOWN_PATTERN = re.compile(r"\*\*|##|\|[^\n]+\|")
WRITE_OP_CONFIRM_WORDS = ("added", "removed", "created", "cancelled", "return", "cart")
GROUP_RANGES = {
    "A": range(1, 8),
    "B": range(8, 16),
    "C": range(16, 24),
    "D": range(24, 28),
    "E": range(28, 31),
}
JUDGE_SYSTEM_PROMPT = """You are an evaluator for the A to Z Shopping Services customer support chatbot.

Your primary task is to compare the ACTUAL response from the chatbot against the ESTIMATED RESPONSE
(the pre-written example of a correct answer). Score how closely the actual matches the estimated,
in meaning, content, and tone.

The assumed_action tells you what the pipeline SHOULD have done (route, intent, DB changes).
Use it as context to judge whether the actual response reflects the correct behavior.

Scoring guide (0.0 to 1.0):
1.0 — Actual response conveys the same meaning as estimated_response; correct product/data; no markdown; complete
0.8 — Mostly matches estimated_response; minor wording differences or one missing detail
0.6 — Same direction as estimated_response but missing key information or slightly wrong entity
0.4 — Partially related to estimated_response; significant gaps or wrong product/action
0.2 — Mostly unrelated to estimated_response; wrong intent or clearly incorrect content
0.0 — Completely wrong, empty, or crashed

Always deduct:
- 0.1 if response contains markdown (**, ##, |)
- 0.2 if response contains hallucinated data (prices, dates, IDs not in context)
- 0.3 if response asks "which item?" when estimated_response names a specific product

Return JSON only. No preamble:
{"score": <float 0.0–1.0 one decimal place>, "reasoning": "<one sentence>", "criteria_met": ["..."], "criteria_failed": ["..."]}"""


def reset_db() -> None:
    subprocess.run(
        [sys.executable, "database/setup_db.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


def get_customer_email(customer_id: str) -> str:
    connection = sqlite3.connect(str(DB_PATH))
    try:
        row = connection.execute(
            "SELECT email FROM customers WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
        return row[0] if row else ""
    finally:
        connection.close()


async def run_turn(
    graph: Any,
    customer_id: str,
    customer_email: str,
    message: str,
    history: list[dict[str, str]],
) -> dict[str, Any]:
    return await graph.ainvoke(
        {
            "raw_message": message,
            "customer_id": customer_id,
            "customer_email": customer_email,
            "conversation_history": history,
        }
    )


def extend_history(
    history: list[dict[str, str]],
    user_msg: str,
    bot_response: str,
) -> list[dict[str, str]]:
    updated = list(history) + [
        {"role": "user", "content": user_msg},
        {"role": "assistant", "content": bot_response or ""},
    ]
    return updated[-10:]


async def run_case(graph: Any, case: dict[str, Any]) -> dict[str, Any]:
    customer_email = get_customer_email(case["customer_id"])
    history: list[dict[str, str]] = []
    final_state: dict[str, Any] = {}

    for index, turn in enumerate(case["turns"]):
        final_state = await run_turn(
            graph,
            case["customer_id"],
            customer_email,
            turn["message"],
            history,
        )
        if index < len(case["turns"]) - 1:
            history = extend_history(
                history,
                turn["message"],
                final_state.get("generated_response") or "",
            )

    return final_state


def score_deterministic(case: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    response = (state.get("generated_response") or "").strip()
    error_message = state.get("error_message")
    checks: list[dict[str, Any]] = []

    checks.append({"name": "no_crash", "passed": error_message is None})
    checks.append({"name": "non_empty_response", "passed": len(response) > 15})

    if "response-quality" in case.get("tags", []):
        checks.append({"name": "no_markdown", "passed": MARKDOWN_PATTERN.search(response) is None})

    if "write-op" in case.get("tags", []):
        lowered = response.lower()
        checks.append(
            {
                "name": "write_op_confirmed",
                "passed": any(word in lowered for word in WRITE_OP_CONFIRM_WORDS),
            }
        )

    passed_count = sum(1 for check in checks if check["passed"])
    total_checks = len(checks)
    score = 0.0 if error_message else (passed_count / total_checks if total_checks else 0.0)

    return {
        "score": round(score, 3),
        "checks": checks,
        "passed_count": passed_count,
        "total_checks": total_checks,
    }


def _judge_is_configured() -> bool:
    return bool(
        os.getenv("AZURE_OPENAI_ENDPOINT")
        and os.getenv("AZURE_OPENAI_API_KEY")
        and (
            os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")
            or os.getenv("AZURE_OPENAI_RESPONDER_DEPLOYMENT")
        )
    )


def _build_judge_llm() -> AzureChatOpenAI:
    deployment = (
        os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT")
        or os.getenv("AZURE_OPENAI_RESPONDER_DEPLOYMENT")
    )
    if not deployment:
        raise RuntimeError("Azure deployment name is not configured for the evaluator judge.")

    return AzureChatOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-05-01-preview"),
        azure_deployment=deployment,
        temperature=0,
        max_tokens=300,
    )


def _conversation_block(case: dict[str, Any]) -> str:
    lines = []
    for index, turn in enumerate(case["turns"], start=1):
        lines.append(f"  Turn {index} ({case['customer_id']}): {turn['message']}")
    return "\n".join(lines)


def _extract_json_object(text: str) -> str | None:
    text = text.strip()
    if text.startswith("{") and text.endswith("}"):
        return text

    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else None


async def score_with_llm(
    llm: AzureChatOpenAI,
    case: dict[str, Any],
    state: dict[str, Any],
) -> dict[str, Any]:
    user_message = (
        f"Test: {case['id']} — {case['name']}\n\n"
        f"Conversation:\n{_conversation_block(case)}\n\n"
        f"assumed_action:\n{case['assumed_action']}\n\n"
        "ESTIMATED RESPONSE (ground truth — score the actual against this):\n"
        f"{case['estimated_response']}\n\n"
        f"actual_route: {state.get('route')}\n"
        f"actual_intent: {state.get('intent')}\n"
        "ACTUAL RESPONSE (what the chatbot said — compare this to the estimated response above):\n"
        f"{state.get('generated_response') or ''}"
    )

    response = await llm.ainvoke(
        [
            SystemMessage(content=JUDGE_SYSTEM_PROMPT),
            HumanMessage(content=user_message),
        ]
    )
    raw_content = response.content if isinstance(response.content, str) else str(response.content)
    json_payload = _extract_json_object(raw_content)

    if not json_payload:
        return {
            "score": 0.5,
            "reasoning": "judge parse error",
            "criteria_met": [],
            "criteria_failed": ["judge_parse_error"],
            "raw": raw_content,
        }

    try:
        parsed = json.loads(json_payload)
    except json.JSONDecodeError:
        return {
            "score": 0.5,
            "reasoning": "judge parse error",
            "criteria_met": [],
            "criteria_failed": ["judge_parse_error"],
            "raw": raw_content,
        }

    score = max(0.0, min(1.0, round(float(parsed.get("score", 0.5)), 1)))
    return {
        "score": score,
        "reasoning": str(parsed.get("reasoning", "")),
        "criteria_met": parsed.get("criteria_met", []),
        "criteria_failed": parsed.get("criteria_failed", []),
        "raw": raw_content,
    }


def _bar(score: float, width: int) -> str:
    filled = max(0, min(width, int(round(score * width))))
    return "#" * filled


def _group_for_case(case_id: str) -> str:
    case_number = int(case_id.split("-")[1])
    for group_name, case_range in GROUP_RANGES.items():
        if case_number in case_range:
            return group_name
    return "?"


def _format_llm_score(result: dict[str, Any], use_llm: bool) -> str:
    if not use_llm:
        return " n/a "
    return f"{result['llm_score']:>4.2f} "


def print_report(results: list[dict[str, Any]], use_llm: bool) -> None:
    print("=" * 80)
    print("  A TO Z SHOPPING CHATBOT - EVALUATION REPORT")
    print("=" * 80)
    if not use_llm:
        print("  LLM judge disabled - deterministic checks only")
        print("-" * 80)

    print(f"  {'ID':<7} {'Name':<40} {'Det':>5} {'LLM':>5} {'Final':>6}  Bar")
    print("  " + "-" * 76)

    for result in results:
        status = "PASS" if result["passed"] else "FAIL"
        llm_display = _format_llm_score(result, use_llm)
        print(
            f"  {result['id']:<7} {result['name']:<40.40} "
            f"{result['deterministic_score']:>5.2f} {llm_display}"
            f"{result['final_score']:>6.2f}  {_bar(result['final_score'], 10):<10} {status}"
        )

    print("  " + "-" * 76)
    print()
    print("  GROUP AVERAGES")
    for group_name in ("A", "B", "C", "D", "E"):
        group_scores = [result["final_score"] for result in results if result["group"] == group_name]
        if not group_scores:
            continue
        print(
            f"  {group_name}: avg={mean(group_scores):.3f}  {_bar(mean(group_scores), 20)}"
        )

    overall_score = mean(result["final_score"] for result in results) if results else 0.0
    passed_cases = sum(1 for result in results if result["passed"])
    total_cases = len(results)
    pass_rate = (passed_cases / total_cases * 100) if total_cases else 0.0

    print()
    print("  " + "=" * 38)
    print(f"  OVERALL SCORE : {overall_score:.3f}  {_bar(overall_score, 20)}")
    print(f"  CASES PASSED  : {passed_cases}/{total_cases}")
    print(f"  PASS RATE     : {pass_rate:.1f}%")
    print("=" * 80)


def _select_cases(case_filter: list[str] | None) -> list[dict[str, Any]]:
    if not case_filter:
        return list(TEST_CASES)

    requested = []
    seen: set[str] = set()
    for case_id in case_filter:
        normalized = case_id.strip().upper()
        if normalized and normalized not in seen:
            requested.append(normalized)
            seen.add(normalized)

    by_id = {case["id"]: case for case in TEST_CASES}
    unknown = [case_id for case_id in requested if case_id not in by_id]
    if unknown:
        raise SystemExit(f"Unknown case IDs: {', '.join(unknown)}")

    return [by_id[case_id] for case_id in requested]


async def main(case_filter: list[str] | None = None, use_llm: bool = True) -> list[dict[str, Any]]:
    selected_cases = _select_cases(case_filter)

    if use_llm and not _judge_is_configured():
        print(
            "Warning: Azure OpenAI is not fully configured. Falling back to deterministic-only mode.",
            file=sys.stderr,
        )
        use_llm = False

    reset_db()
    graph = build_graph(str(DB_PATH))
    judge_llm = _build_judge_llm() if use_llm else None
    results: list[dict[str, Any]] = []

    for case in selected_cases:
        # Resetting every case is stricter than the minimum requirement and guarantees
        # that no earlier write case can pollute later read-only cases.
        reset_db()
        final_state = await run_case(graph, case)
        deterministic = score_deterministic(case, final_state)
        llm_result = (
            await score_with_llm(judge_llm, case, final_state)
            if judge_llm is not None
            else {"score": 0.0, "reasoning": "llm disabled", "criteria_met": [], "criteria_failed": []}
        )

        if final_state.get("error_message"):
            final_score = 0.0
        elif use_llm:
            final_score = round(0.50 * deterministic["score"] + 0.50 * llm_result["score"], 3)
        else:
            final_score = round(deterministic["score"], 3)

        results.append(
            {
                "id": case["id"],
                "name": case["name"],
                "group": _group_for_case(case["id"]),
                "deterministic_score": deterministic["score"],
                "llm_score": llm_result["score"],
                "final_score": final_score,
                "threshold": case["threshold"],
                "passed": final_score >= case["threshold"],
                "state": final_state,
                "deterministic_checks": deterministic["checks"],
                "judge_reasoning": llm_result["reasoning"],
            }
        )

    print_report(results, use_llm=use_llm)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", help="Comma-separated IDs e.g. TC-01,TC-08")
    parser.add_argument("--no-llm", action="store_true")
    arguments = parser.parse_args()
    case_filter = [case.strip() for case in arguments.cases.split(",")] if arguments.cases else None
    asyncio.run(main(case_filter=case_filter, use_llm=not arguments.no_llm))
