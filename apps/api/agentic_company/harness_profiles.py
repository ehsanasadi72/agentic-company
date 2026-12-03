"""Versioned read-harness ceilings; profiles restrict rather than grant authority.

Version 1 applies to explicitly confirmed native read bundles. New versions
must retain historical definitions and require a fresh operator quote.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

HarnessName = Literal["fast", "research", "engineering", "high_assurance"]


class HarnessProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: HarnessName
    version: Literal[1] = 1
    max_model_calls: StrictInt = Field(ge=2, le=4)
    max_context_tokens: StrictInt = Field(ge=1, le=10_000_000)
    max_output_tokens: StrictInt = Field(ge=1, le=2048)
    allowed_tools: tuple[str, ...]
    effect: Literal["read"] = "read"
    max_delegations: Literal[0] = 0
    review: Literal["operator_confirmed_quote"] = "operator_confirmed_quote"


_KNOWLEDGE = ("knowledge.artifact_excerpt", "knowledge.search")
_PROFILES = {
    "fast": HarnessProfile(name="fast", max_model_calls=2,
        max_context_tokens=32768, max_output_tokens=256,
        allowed_tools=_KNOWLEDGE),
    "research": HarnessProfile(name="research", max_model_calls=4,
        max_context_tokens=131072, max_output_tokens=1024,
        allowed_tools=("http.read", *_KNOWLEDGE)),
    "engineering": HarnessProfile(name="engineering", max_model_calls=4,
        max_context_tokens=131072, max_output_tokens=2048,
        allowed_tools=(*_KNOWLEDGE, "repository.inspect", "woocommerce.catalog_read")),
    "high_assurance": HarnessProfile(name="high_assurance", max_model_calls=3,
        max_context_tokens=65536, max_output_tokens=1024,
        allowed_tools=("http.read", *_KNOWLEDGE, "repository.inspect")),
}


def profile_for(name: HarnessName) -> HarnessProfile:
    try:
        return _PROFILES[name]
    except (KeyError, TypeError):
        raise ValueError("HARNESS_PROFILE_INVALID") from None


def require_canonical_profile(profile: HarnessProfile) -> None:
    if profile != profile_for(profile.name):
        raise ValueError("HARNESS_PROFILE_CHANGED")
