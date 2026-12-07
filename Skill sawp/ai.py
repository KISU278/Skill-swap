"""Tiny AI helper. Works with Gemini, OpenAI or Anthropic through plain REST calls.

Set ONE of these environment variables (or paste a key in the app sidebar):
    GEMINI_API_KEY      (optional GEMINI_MODEL, default gemini-2.5-flash)
    OPENAI_API_KEY      (optional OPENAI_MODEL, default gpt-4o-mini)
    ANTHROPIC_API_KEY   (optional ANTHROPIC_MODEL, default claude-haiku-5-5)
If a model name is rejected, set the matching *_MODEL variable to a model your key can use.
With no key the app still works in offline mode (keyword matching + template plans).
"""
import json
import os
import time

import requests

KEY_VARS = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


def _post(url, **kwargs):
    """requests.post that waits and retries when the free tier says 'too many requests' (429) or is busy (503)."""
    for attempt in range(3):
        r = requests.post(url, **kwargs)
        if r.status_code not in (429, 503) or attempt == 2:
            return r
        time.sleep(4 * (attempt + 1))
    return r


def provider():
    forced = os.getenv("SKILLSWAP_PROVIDER")
    if forced in KEY_VARS and os.getenv(KEY_VARS[forced]):
        return forced
    for name, var in KEY_VARS.items():
        if os.getenv(var):
            return name
    return None


def ai_available():
    return provider() is not None


def ask_ai(prompt, system="You are a helpful assistant.", json_mode=False, timeout=40):
    p = provider()
    if p == "gemini":
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        body = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        r = _post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    if p == "openai":
        body = {
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "temperature": 0.2,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        r = _post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
            json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    if p == "anthropic":
        r = _post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
            json={"model": os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5"), "max_tokens": 1500,
                  "system": system, "messages": [{"role": "user", "content": prompt}]},
            timeout=timeout)
        r.raise_for_status()
        return r.json()["content"][0]["text"]
    raise RuntimeError("No AI key configured")


def parse_json(text):
    """Pull the first JSON object out of a model reply (tolerates code fences)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in reply")
    return json.loads(text[start:end + 1])
