import os


def _rate(name: str, default: float) -> float:
    try:
        return max(0.0, float(os.getenv(name, str(default)) or default))
    except (TypeError, ValueError):
        return default


ELEVENLABS_USD_PER_CREDIT = _rate("PARSEL_ELEVENLABS_USD_PER_CREDIT", 0.00022)
GEMINI_INPUT_USD_PER_1M = _rate("PARSEL_GEMINI_INPUT_USD_PER_1M", 0.30)
GEMINI_OUTPUT_USD_PER_1M = _rate("PARSEL_GEMINI_OUTPUT_USD_PER_1M", 2.50)
LOCAL_USD_PER_1M_TOKENS = _rate("PARSEL_LOCAL_USD_PER_1M_TOKENS", 0.10)


def elevenlabs_usage(text: str, credits: int | None = None) -> dict:
    units = int(credits if credits is not None else max(0, len(text or "")))
    return {
        "provider": "ElevenLabs",
        "kind": "tts",
        "units": units,
        "unit_name": "credit",
        "cost_usd": round(units * ELEVENLABS_USD_PER_CREDIT, 6),
    }


def gemini_usage(prompt_tokens: int, output_tokens: int) -> dict:
    prompt_tokens = max(0, int(prompt_tokens or 0))
    output_tokens = max(0, int(output_tokens or 0))
    cost = (
        prompt_tokens * GEMINI_INPUT_USD_PER_1M / 1_000_000
        + output_tokens * GEMINI_OUTPUT_USD_PER_1M / 1_000_000
    )
    return {
        "provider": "Gemini",
        "kind": "text",
        "units": prompt_tokens + output_tokens,
        "unit_name": "token",
        "input_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "cost_usd": round(cost, 6),
    }


def local_usage(prompt_tokens: int, output_tokens: int, model: str = "") -> dict:
    prompt_tokens = max(0, int(prompt_tokens or 0))
    output_tokens = max(0, int(output_tokens or 0))
    total = prompt_tokens + output_tokens
    return {
        "provider": "Local LLM",
        "kind": "storyboard",
        "units": total,
        "unit_name": "token",
        "input_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "model": model,
        "cost_usd": round(total * LOCAL_USD_PER_1M_TOKENS / 1_000_000, 6),
    }
