"""Turns AI provider errors into messages a student can act on."""


def friendly_ai_error(exc: Exception) -> str:
    text = str(exc)
    lowered = text.lower()
    code = getattr(exc, "code", None)
    if code in (500, 502, 503, 504) or "unavailable" in lowered or "high demand" in lowered or "overloaded" in lowered:
        return ("Gemini is overloaded right now. That's on Google's side and usually passes within a minute or two. "
                "Please try again shortly.")
    if code == 429 or "quota" in lowered or "resource_exhausted" in lowered:
        return "Gemini's usage limit was reached. Wait a little and try again (the free tier has per-minute and daily limits)."
    if "api key" in lowered or code in (401, 403) or "permission" in lowered:
        return "The Gemini API key was rejected. Check GEMINI_API_KEY in backend/.env."
    return f"The AI couldn't answer right now: {text[:200]}"
