def score_lead(*, job_title: str, company_size: int, email: str, engagement_score: float) -> int:
    """Transparent heuristic score (0-100), deliberately not an ML prediction."""
    score = 0
    title = job_title.lower()
    if any(word in title for word in ("chief", "vp", "vice president", "director", "head")):
        score += 35
    elif any(word in title for word in ("manager", "lead")):
        score += 25
    elif title.strip():
        score += 10
    if company_size >= 1000:
        score += 25
    elif company_size >= 200:
        score += 20
    elif company_size >= 50:
        score += 12
    elif company_size > 0:
        score += 5
    domain = email.rsplit("@", 1)[-1].lower()
    if domain not in {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com"}:
        score += 15
    score += round(max(0, min(engagement_score, 10)) * 2.5)
    return min(score, 100)
