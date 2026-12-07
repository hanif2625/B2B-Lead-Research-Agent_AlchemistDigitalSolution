
"""Autonomous research agent (Gemini function-calling loop) + scoring + outreach (+ regeneration)."""

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass, field

from google.genai import types

from app.agent import prompts
from app.agent.scoring import finalize_score
from app.config import Settings, get_settings
from app.events import EventCallback, emit
from app.llm.gemini_client import GeminiClient, build_tool
from app.models import (
    CompanyResearch,
    DraftMessage,
    ICPCriteria,
    ICPScore,
    OutreachMessage,
    OutreachPackage,
    SenderProfile,
    ToolCallRecord,
)
from app.tools import TOOL_DECLARATIONS, execute_tool
from app.utils import truncate

logger = logging.getLogger(__name__)


@dataclass
class ResearchOutcome:
    research: CompanyResearch
    trace: list[ToolCallRecord] = field(default_factory=list)
    iterations: int = 0
    duration_seconds: float = 0.0


def apply_sender_signature(
    message: OutreachMessage,
    sender: SenderProfile,
) -> None:
    """Enforce one correct signature on email messages only."""

    if message.channel not in ("email", "follow_up_email"):
        return

    body = (message.body or "").strip()

    if not body:
        body = ""

    lines = body.splitlines()

    signoffs = {
        "best regards,",
        "best regards",
        "best,",
        "kind regards,",
        "kind regards",
        "regards,",
        "regards",
        "sincerely,",
        "sincerely",
        "warm regards,",
        "warm regards",
        "thanks,",
        "thanks",
        "thank you,",
        "thank you",
        "all the best,",
        "all the best",
    }

    placeholders = {
        "your name",
        "your company",
        "your title",
        "your email",
        "your email address",
        "[your name]",
        "[your company]",
        "[your title]",
        "[your email]",
        "sender name",
        "sender company",
    }

    sender_values = {
        value.strip().casefold()
        for value in (
            sender.name,
            sender.company,
            sender.email,
        )
        if value and value.strip()
    }

    # Remove trailing blank lines.
    while lines and not lines[-1].strip():
        lines.pop()

    # Remove an existing sign-off and signature near the end.
    for index in range(max(0, len(lines) - 7), len(lines)):
        if lines[index].strip().casefold() in signoffs:
            lines = lines[:index]
            break

    # Remove existing sender details and generic placeholders
    # if Gemini generated them without a recognized sign-off.
    while lines:
        last_line = lines[-1].strip()
        normalized = last_line.casefold()

        if (
            normalized in sender_values
            or normalized in placeholders
            or re.fullmatch(
                r"\[?(your name|your company|your title|your email)\]?",
                normalized,
            )
        ):
            lines.pop()
            continue

        break

    clean_body = "\n".join(lines).strip()

    signature_lines = [
        "Best regards,",
        sender.name.strip(),
        sender.company.strip(),
    ]

    if sender.email and sender.email.strip():
        signature_lines.append(sender.email.strip())

    signature = "\n".join(signature_lines)

    message.body = (
        f"{clean_body}\n\n{signature}"
        if clean_body
        else signature
    )


class LeadAgent:
    def __init__(
        self,
        gemini: GeminiClient | None = None,
        settings: Settings | None = None,
    ):
        self.settings = settings or get_settings()
        self.gemini = gemini or GeminiClient(self.settings)
        self.tool = build_tool(TOOL_DECLARATIONS)

    # ---------- Stage 1: tool-calling research loop ----------

    async def research(
        self,
        company: str,
        website: str | None,
        icp: ICPCriteria,
        on_event: EventCallback | None = None,
    ) -> ResearchOutcome:

        t0 = time.perf_counter()

        contents: list[types.Content] = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text=prompts.research_task(company, website, icp)
                    )
                ],
            )
        ]

        trace: list[ToolCallRecord] = []
        raw_results: list[tuple[str, dict, dict]] = []
        notes = ""
        iterations = 0

        for i in range(self.settings.agent_max_iterations):
            iterations = i + 1

            emit(
                on_event,
                type="iteration",
                iteration=iterations,
                message=f"Planning step {iterations}",
            )

            resp = await self.gemini.generate(
                contents,
                prompts.RESEARCH_SYSTEM,
                tools=[self.tool],
                temperature=0.2,
            )

            cand = resp.candidates[0] if resp.candidates else None

            if cand is None or cand.content is None or not cand.content.parts:
                break

            contents.append(cand.content)

            calls = [
                p.function_call
                for p in cand.content.parts
                if getattr(p, "function_call", None)
            ]

            if not calls:
                notes = "".join(
                    p.text or ""
                    for p in cand.content.parts
                    if getattr(p, "text", None)
                )
                break

            logger.info(
                "Iteration %s: %s",
                iterations,
                [c.name for c in calls],
            )

            call_ids = [
                f"{iterations}-{n}"
                for n in range(len(calls))
            ]

            for cid, call in zip(call_ids, calls):
                emit(
                    on_event,
                    type="tool_call",
                    call_id=cid,
                    name=call.name,
                    args=dict(call.args or {}),
                )

            outputs = await asyncio.gather(
                *(
                    execute_tool(call.name, dict(call.args or {}))
                    for call in calls
                )
            )

            response_parts = []

            for cid, call, output in zip(call_ids, calls, outputs):
                result, ok, ms = output
                args = dict(call.args or {})

                preview = truncate(
                    json.dumps(result, default=str),
                    300,
                )

                trace.append(
                    ToolCallRecord(
                        name=call.name,
                        args=args,
                        ok=ok,
                        duration_ms=ms,
                        result_preview=preview,
                    )
                )

                raw_results.append(
                    (call.name, args, result)
                )

                emit(
                    on_event,
                    type="tool_result",
                    call_id=cid,
                    name=call.name,
                    ok=ok,
                    duration_ms=ms,
                    preview=preview,
                )

                response_parts.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response={
                            "result": json.loads(
                                truncate_json(result, 9000)
                            )
                        },
                    )
                )

            contents.append(
                types.Content(
                    role="user",
                    parts=response_parts,
                )
            )

        else:
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=(
                                "Tool budget reached. Summarize everything "
                                "found so far in plain text."
                            )
                        )
                    ],
                )
            )

            resp = await self.gemini.generate(
                contents,
                prompts.RESEARCH_SYSTEM,
                temperature=0.2,
            )

            notes = resp.text or ""

        emit(
            on_event,
            type="stage",
            stage="synthesis",
            message="Structuring research findings",
        )

        digest = "\n\n".join(
            (
                f"[{name}] args={json.dumps(args, default=str)}\n"
                f"{truncate(json.dumps(result, default=str), 5000)}"
            )
            for name, args, result in raw_results
        ) or "(no tool results)"

        research = await self.gemini.generate_structured(
            prompts.synth_prompt(
                company,
                website,
                notes or "(none)",
                digest,
            ),
            CompanyResearch,
            prompts.SYNTH_SYSTEM,
        )

        if not research.company_name:
            research.company_name = company

        research.website = research.website or website

        return ResearchOutcome(
            research,
            trace,
            iterations,
            round(time.perf_counter() - t0, 2),
        )

    # ---------- Stage 2: ICP scoring ----------

    async def score(
        self,
        research: CompanyResearch,
        icp: ICPCriteria,
    ) -> ICPScore:

        raw = await self.gemini.generate_structured(
            prompts.score_prompt(
                research.model_dump_json(indent=1),
                icp,
            ),
            ICPScore,
            prompts.SCORE_SYSTEM,
        )

        return finalize_score(
            raw,
            icp,
            self.settings.min_icp_score_for_outreach,
        )

    # ---------- Stage 3: outreach ----------

    async def outreach(
        self,
        research: CompanyResearch,
        score: ICPScore,
        icp: ICPCriteria,
        sender: SenderProfile,
    ) -> OutreachPackage:

        pkg = await self.gemini.generate_structured(
            prompts.outreach_prompt(
                research.model_dump_json(indent=1),
                score.model_dump_json(indent=1),
                sender,
                icp,
            ),
            OutreachPackage,
            prompts.OUTREACH_SYSTEM,
            temperature=0.6,
        )

        # Normalize channels and system-managed fields.
        pkg.primary_email.channel = "email"
        pkg.follow_up_email.channel = "follow_up_email"
        pkg.linkedin_message.channel = "linkedin_dm"

        pkg.linkedin_message.subject = None

        for message in (
            pkg.primary_email,
            pkg.follow_up_email,
            pkg.linkedin_message,
        ):
            message.id = None
            message.status = "pending_approval"
            message.rejection_reason = None

        # Enforce the sender signature automatically.
        apply_sender_signature(
            pkg.primary_email,
            sender,
        )

        apply_sender_signature(
            pkg.follow_up_email,
            sender,
        )

        return pkg

    # ---------- Regenerate one message with a user instruction ----------

    async def regenerate_message(
        self,
        research: CompanyResearch,
        score: ICPScore,
        icp: ICPCriteria,
        sender: SenderProfile,
        channel: str,
        instruction: str,
        current: DraftMessage | None = None,
    ) -> OutreachMessage:

        cur = current or DraftMessage()

        msg = await self.gemini.generate_structured(
            prompts.regenerate_prompt(
                research.model_dump_json(indent=1),
                score.model_dump_json(indent=1),
                sender,
                icp,
                channel,
                instruction,
                cur.subject,
                cur.body,
            ),
            OutreachMessage,
            prompts.OUTREACH_SYSTEM,
            temperature=0.7,
        )

        msg.channel = channel
        msg.id = None
        msg.status = "pending_approval"
        msg.rejection_reason = None

        if channel == "linkedin_dm":
            msg.subject = None

        # Apply the same signature rule to regenerated emails.
        apply_sender_signature(
            msg,
            sender,
        )

        return msg


def truncate_json(obj: dict, limit: int) -> str:
    """Return valid JSON text <= ~limit chars by trimming the longest string fields."""

    s = json.dumps(obj, default=str)

    if len(s) <= limit:
        return s

    def shrink(v, cap):
        if isinstance(v, str):
            return v[:cap]

        if isinstance(v, list):
            return [
                shrink(x, cap)
                for x in v[:12]
            ]

        if isinstance(v, dict):
            return {
                k: shrink(x, cap)
                for k, x in v.items()
            }

        return v

    for cap in (3000, 1500, 600, 250):
        s = json.dumps(
            shrink(obj, cap),
            default=str,
        )

        if len(s) <= limit:
            return s

    return json.dumps(
        {
            "note": "result too large",
            "preview": s[:limit - 60],
        }
    )
