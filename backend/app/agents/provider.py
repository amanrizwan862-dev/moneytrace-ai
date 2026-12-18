import json
import re
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field


REVIEW_TEXT = {
    "timing": "Compare the transfers in chronological order and inspect the timing behind this finding.",
    "counterparties": "Review the counterparties and verify their relationship using supporting records.",
    "amounts": "Compare transfer amounts with the account's prior behavior and the available source records.",
    "model_context": "Review the transaction characteristics that contributed to the anomaly finding.",
}
SIGNAL_ACTIONS = {
    "circular_flow": ("timing", "counterparties"),
    "rapid_movement": ("timing", "amounts"),
    "high_connectivity": ("counterparties",),
    "possible_structuring": ("amounts", "timing"),
    "transaction_burst": ("timing",),
    "unusual_amount": ("amounts",),
    "isolation_forest": ("model_context",),
}


class RecommendedReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(pattern=r"^E[0-9]{2}$")
    action: Literal["timing", "counterparties", "amounts", "model_context"]


class ProviderResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observations: list[RecommendedReview] = Field(min_length=1, max_length=3)


def configured(settings):
    return bool(
        settings.gemini_api_key and settings.gemini_api_key.get_secret_value()
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}", settings.gemini_model)
    )


def provider_state(settings):
    return {
        "provider": "gemini",
        "configured": configured(settings),
        "available": configured(settings) and settings.gemini_allow_external,
    }


def gemini_review(settings, evidence):
    catalog = {
        entry["id"]: (entry["code"], SIGNAL_ACTIONS[entry["code"]])
        for entry in evidence if entry["code"] in SIGNAL_ACTIONS
    }
    if not catalog:
        return None
    inputs = [
        {"evidence_id": identifier, "signal_type": code, "allowed_actions": actions}
        for identifier, (code, actions) in catalog.items()
    ]
    prompt = (
        "Choose one to three existing evidence items that deserve a human review. "
        "For each, select one action from its allowed_actions. Return only the requested JSON. "
        "The evidence types are screening signals. "
        + json.dumps(inputs, separators=(",", ":"))
    )
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent",
            headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value()},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": ProviderResponse.model_json_schema(),
                    "maxOutputTokens": 768,
                },
            },
            timeout=10,
        )
        response.raise_for_status()
        candidate = response.json()["candidates"][0]
        content = "".join(
            part.get("text", "") for part in candidate["content"]["parts"] if not part.get("thought")
        )
        if len(content) > 4096:
            return None
        parsed = ProviderResponse.model_validate_json(content)
        seen = set()
        interpretations = []
        for item in parsed.observations:
            if item.evidence_id in seen or item.evidence_id not in catalog:
                return None
            if item.action not in catalog[item.evidence_id][1]:
                return None
            seen.add(item.evidence_id)
            interpretations.append({"evidence_id": item.evidence_id, "text": REVIEW_TEXT[item.action]})
        return interpretations
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return None
