from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path


OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"


def call_openai_markdown(
    prompt: str,
    text: str,
    image_paths: list[Path] | None = None,
    model: str | None = None,
    api_key: str | None = None,
    max_output_tokens: int = 12000,
) -> str:
    api_key = api_key or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")
    model = model or os.getenv("OPENAI_MODEL", "gpt-4.1")
    content: list[dict[str, str]] = [
        {"type": "input_text", "text": prompt},
        {"type": "input_text", "text": text},
    ]
    for image_path in image_paths or []:
        content.append(
            {
                "type": "input_image",
                "image_url": image_to_data_url(image_path),
            }
        )

    payload = {
        "model": model,
        "input": [{"role": "user", "content": content}],
        "max_output_tokens": max_output_tokens,
    }
    req = urllib.request.Request(
        OPENAI_RESPONSES_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"OpenAI API error {exc.code}: {body}") from exc
    return extract_output_text(result)


def image_to_data_url(path: Path) -> str:
    suffix = path.suffix.lower()
    mime = "image/png"
    if suffix in {".jpg", ".jpeg"}:
        mime = "image/jpeg"
    elif suffix == ".webp":
        mime = "image/webp"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def extract_output_text(result: dict) -> str:
    if isinstance(result.get("output_text"), str):
        return result["output_text"]
    parts: list[str] = []
    for item in result.get("output", []):
        for content in item.get("content", []):
            text = content.get("text")
            if isinstance(text, str):
                parts.append(text)
    if parts:
        return "\n".join(parts)
    return json.dumps(result, ensure_ascii=False, indent=2)
