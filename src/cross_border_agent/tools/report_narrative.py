"""TC-17 deterministic fallback; no LLM Provider is configured."""


def compose_report_narrative(*, claim_scope: str, limitations: list[str]) -> str:
    return f"Scope: {claim_scope}\n\nLimitations:\n" + "\n".join(
        f"- {item}" for item in limitations
    )
