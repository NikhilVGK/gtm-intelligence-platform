import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


def rule_based_enrichment(*, email: str, company_size: int) -> dict:
    return {
        "company_domain": email.rsplit("@", 1)[-1],
        "company_size_band": (
            "enterprise" if company_size >= 1000 else "mid_market" if company_size >= 50 else "small_or_unknown"
        ),
        "source": "local_rule_based_enrichment",
    }


def claude_account_summary(
    *,
    company: str,
    company_domain: str,
    job_title: str,
    company_size: int,
    api_key: str,
    model: str,
    transport: httpx.BaseTransport | None = None,
) -> str:
    prompt = (
        "You help a sales team understand an account. Use ONLY the facts below. "
        "Do not add facts that are not given. Reply with one neutral sentence describing the "
        "role and company context, or exactly 'Not enough information' if the facts are too thin.\n\n"
        f"Company: {company}\nCompany domain: {company_domain}\n"
        f"Job title: {job_title or 'unknown'}\nCompany size: {company_size}"
    )
    with httpx.Client(transport=transport, timeout=20) as client:
        response = client.post(
            ANTHROPIC_URL,
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": model,
                "max_tokens": 200,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
    response.raise_for_status()
    text = "".join(
        block.get("text", "") for block in response.json().get("content", []) if block.get("type") == "text"
    )
    return text.strip()


def enrich(
    *,
    email: str,
    company: str,
    job_title: str,
    company_size: int,
    transport: httpx.BaseTransport | None = None,
) -> dict:
    """Rule-based enrichment, plus an optional Claude summary when a key is configured.

    If the Claude call fails, the rule-based result is returned so the lead is still processed.
    """
    base = rule_based_enrichment(email=email, company_size=company_size)
    if not settings.anthropic_api_key:
        return base
    try:
        summary = claude_account_summary(
            company=company,
            company_domain=base["company_domain"],
            job_title=job_title,
            company_size=company_size,
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            transport=transport,
        )
    except httpx.HTTPError as exc:
        logger.warning("Claude enrichment failed, keeping rule-based result: %s", exc)
        return base
    return {**base, "account_summary": summary, "source": "rule_based_plus_claude"}
