"""Claude client for text-to-SQL and grounded narration. Uses the official Anthropic SDK.
Everything here is optional: with no ANTHROPIC_API_KEY the app falls back to the offline semantic engine."""
import json
import os

MODEL = os.environ.get("ZIPPTO_LLM_MODEL", "claude-opus-5-5")


def available():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _client():
    import anthropic
    return anthropic.Anthropic(max_retries=2, timeout=60.0)


def structured(system, user, schema, effort="low", max_tokens=4000):
    """One Messages call that must return JSON matching `schema`. Returns (dict, meta)."""
    import anthropic
    client = _client()
    try:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        )
    except anthropic.BadRequestError as e:
        raise RuntimeError(f"Claude rejected the request: {e.message}") from e
    except anthropic.AuthenticationError as e:
        raise RuntimeError("The ANTHROPIC_API_KEY was not accepted.") from e
    except anthropic.RateLimitError as e:
        raise RuntimeError("Claude is rate-limited right now. Try again shortly.") from e
    except anthropic.APIStatusError as e:
        raise RuntimeError(f"Claude API error {e.status_code}.") from e
    except anthropic.APIConnectionError as e:
        raise RuntimeError("Could not reach the Claude API.") from e
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request.")
    text = "".join(b.text for b in resp.content if b.type == "text")
    meta = {"model": resp.model, "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    return json.loads(text), meta
