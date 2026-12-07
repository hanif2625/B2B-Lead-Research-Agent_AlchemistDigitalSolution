
from app.models.icp import ICPCriteria
from app.models.outreach import SenderProfile


RESEARCH_SYSTEM = """You are a B2B sales research analyst. Research the target company using the tools.
Rules:
- Start by finding/confirming the official website, then scrape the homepage and 1-2 useful pages (about, careers, customers).
- Call find_company_signals once for funding/hiring/news/leadership.
- Call independent tools in the same turn when possible. Stop after you have enough (max ~6 tool calls total).
- Only trust facts that appear in tool results. Never invent people, numbers or news.
- When done, reply with a short plain-text research summary of what you found (facts + source URLs)."""


SYNTH_SYSTEM = (
    "You convert raw research notes into structured data. Use ONLY facts present in the notes. "
    "Use null / empty lists when unknown and list what is missing in research_gaps. "
    "Put source URLs in sources. Set research_confidence honestly (0-1)."
)


SCORE_SYSTEM = (
    "You are a strict B2B lead qualification analyst. Score the company against the ICP using only the "
    "research provided. Be conservative when evidence is missing."
)


OUTREACH_SYSTEM = (
    "You are an expert B2B copywriter. Write concise, specific, non-spammy outreach that references real "
    "findings from the research. Never fabricate facts. No hype, no fake familiarity. "
    "Use the provided sender identity accurately. "
    "For email and follow-up email, include the sender signature exactly as instructed. "
    "Never add a formal email signature to LinkedIn messages."
)


CRITERIA = [
    "industry_fit",
    "company_size_fit",
    "geography_fit",
    "technology_fit",
    "pain_point_fit",
    "buying_signals",
]


def research_task(
    company: str,
    website: str | None,
    icp: ICPCriteria,
) -> str:
    return (
        f"Target company: {company}\n"
        f"Known website: {website or 'unknown'}\n"
        f"We sell to: {icp.description or icp.name}. "
        f"Target industries: {', '.join(icp.industries) or 'any'}.\n"
        f"Gather: what they do, industry, HQ, size, funding, tech stack, "
        f"hiring and news signals, key decision makers "
        f"(titles like {', '.join(icp.target_titles) or 'senior leaders'})."
    )


def synth_prompt(
    company: str,
    website: str | None,
    notes: str,
    digest: str,
) -> str:
    return (
        f"Company: {company}\n"
        f"Website hint: {website or 'unknown'}\n\n"
        f"=== ANALYST NOTES ===\n{notes}\n\n"
        f"=== RAW TOOL RESULTS ===\n{digest}\n\n"
        "Produce the CompanyResearch JSON."
    )


def score_prompt(
    research_json: str,
    icp: ICPCriteria,
) -> str:
    return (
        f"ICP:\n{icp.model_dump_json(indent=1)}\n\n"
        f"COMPANY RESEARCH:\n{research_json}\n\n"
        f"Score each of these criteria from 0-10 with rationale and evidence: "
        f"{', '.join(CRITERIA)}.\n"
        "List any ICP disqualifiers that clearly apply in disqualifiers_triggered "
        "(empty if none).\n"
        "Write a 2-3 sentence summary, recommended_persona "
        "(job title to contact) and recommended_angle.\n"
        "Set overall_score to 0 (it is recomputed by the system)."
    )


def signature_instructions(sender: SenderProfile) -> str:
    lines = [
        "Best regards,",
        sender.name.strip(),
        sender.company.strip(),
    ]

    if sender.email and sender.email.strip():
        lines.append(sender.email.strip())

    signature = "\n".join(lines)

    return (
        "\n\nEMAIL SIGNATURE REQUIREMENTS:\n"
        "- For primary_email and follow_up_email, end the body with this exact signature:\n"
        f"{signature}\n"
        "- Include the signature only once.\n"
        "- Do not use placeholders such as Your Name or Your Company.\n"
        "- Do not add anything after the signature.\n"
        "- Do not add this formal signature to LinkedIn messages."
    )


def outreach_prompt(
    research_json: str,
    score_json: str,
    sender: SenderProfile,
    icp: ICPCriteria,
) -> str:
    return (
        f"SENDER:\n{sender.model_dump_json(indent=1)}\n\n"
        f"TARGET PERSONAS: {', '.join(icp.target_titles) or 'senior decision maker'}\n\n"
        f"COMPANY RESEARCH:\n{research_json}\n\n"
        f"ICP SCORE:\n{score_json}\n\n"
        "Write: primary_email (subject + body, <=120 words), "
        "linkedin_message (<=60 words, no subject), "
        "follow_up_email (<=70 words, new angle). "
        "Each must cite at least one concrete, true detail from the research "
        "in personalization_hooks, and end with a low-friction call_to_action. "
        "If a real contact name exists in key_contacts use it, otherwise address "
        "the role generically. Fill personalization_notes with what to verify "
        "before sending.\n"
        "Set channel to email / linkedin_dm / follow_up_email respectively, "
        "leave id null, status pending_approval, rejection_reason null."
        f"{signature_instructions(sender)}"
    )


CHANNEL_RULES = {
    "email": (
        "primary cold email: subject line required, <=120 words"
    ),
    "follow_up_email": (
        "follow-up email: subject line required, <=70 words, "
        "must use a different angle than the first email"
    ),
    "linkedin_dm": (
        "LinkedIn direct message: NO subject (null), <=60 words, conversational"
    ),
}


def regenerate_prompt(
    research_json: str,
    score_json: str,
    sender: SenderProfile,
    icp: ICPCriteria,
    channel: str,
    instruction: str,
    current_subject: str | None,
    current_body: str,
) -> str:
    draft = (
        f"CURRENT DRAFT (subject: {current_subject or 'n/a'}):\n"
        f"{current_body}\n\n"
        if current_body.strip()
        else "There is no draft yet; write the first version.\n\n"
    )

    signature_rules = (
        signature_instructions(sender)
        if channel in ("email", "follow_up_email")
        else "\nDo not add a formal email signature to this LinkedIn message."
    )

    return (
        f"SENDER:\n{sender.model_dump_json(indent=1)}\n\n"
        f"TARGET PERSONAS: {', '.join(icp.target_titles) or 'senior decision maker'}\n\n"
        f"COMPANY RESEARCH:\n{research_json}\n\n"
        f"ICP SCORE:\n{score_json}\n\n"
        f"{draft}"
        f"TASK: write a new {CHANNEL_RULES.get(channel, channel)}.\n"
        f"EDITING INSTRUCTION FROM THE USER: "
        f"{instruction.strip() or 'Improve it and make it more specific to the research.'}\n"
        f"Set channel to {channel}, leave id null, status pending_approval, "
        "rejection_reason null. Use only true facts from the research, "
        "list the ones you used in personalization_hooks, "
        "end with a low-friction call_to_action."
        f"{signature_rules}"
    )
