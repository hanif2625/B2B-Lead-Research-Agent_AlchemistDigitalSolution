from app.models.icp import DEFAULT_WEIGHTS, ICPCriteria, ICPScore, LeadTier


def finalize_score(score: ICPScore, icp: ICPCriteria, min_qualified: float) -> ICPScore:
    """Deterministic overall score/tier from LLM criterion scores (don't trust LLM arithmetic)."""
    weights = icp.weights or DEFAULT_WEIGHTS
    total_w = used = 0.0
    for cs in score.criterion_scores:
        w = float(weights.get(cs.criterion, 0.0))
        total_w += w
        used += (cs.score / 10.0) * w
    overall = round((used / total_w) * 100, 1) if total_w > 0 else 0.0

    if score.disqualifiers_triggered:
        tier = LeadTier.disqualified
    elif overall >= 80:
        tier = LeadTier.hot
    elif overall >= 60:
        tier = LeadTier.warm
    else:
        tier = LeadTier.cold

    score.overall_score = overall
    score.tier = tier
    score.qualified = tier != LeadTier.disqualified and overall >= min_qualified
    return score
