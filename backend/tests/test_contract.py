"""The backend's copy of the contract must match what the AI service publishes.

ai_openapi.json is a snapshot of the AI service's OpenAPI schema. It is only as
fresh as its last regeneration: after every change to ai-service/, run the command
in docs/testing.md (Test the backend) and commit the new file."""

import json
from pathlib import Path

from app.ai_client import PresetSuggestion
from app.models import SuggestRequest

PUBLISHED = json.loads((Path(__file__).parent / "ai_openapi.json").read_text())
SCHEMAS = PUBLISHED["components"]["schemas"]


def fields(schema: dict) -> dict:
    """Field names, types and limits. Titles and descriptions do not matter."""
    return {
        name: {k: v for k, v in rules.items() if k not in ("title", "description")}
        for name, rules in schema["properties"].items()
    }


def test_post_suggest_takes_and_returns_the_models_we_check():
    post = PUBLISHED["paths"]["/suggest"]["post"]
    body = post["requestBody"]["content"]["application/json"]["schema"]
    reply = post["responses"]["200"]["content"]["application/json"]["schema"]
    assert body == {"$ref": "#/components/schemas/SuggestRequest"}
    assert reply == {"$ref": "#/components/schemas/PresetSuggestion"}


def test_backend_and_ai_service_agree():
    # Reply: each field we read must exist on their side, with the same type and
    # limits. A new field on their side is fine: our copy ignores unknown fields.
    ours = fields(PresetSuggestion.model_json_schema())
    theirs = fields(SCHEMAS["PresetSuggestion"])
    assert {name: theirs.get(name) for name in ours} == ours
    # Request: the description we accept must be exactly the one they accept, and
    # every field they require must be one we send.
    our_request = SuggestRequest.model_json_schema()
    their_request = SCHEMAS["SuggestRequest"]
    assert fields(their_request)["description"] == fields(our_request)["description"]
    assert set(their_request["required"]) <= set(our_request["properties"])
