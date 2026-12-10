"""OpenAI-compatible AI client and safe project writer for the AI Builder."""

import json
import os
import re

import requests

import secure_store
from app_config import get_setting, save_setting
from i18n import tr
from net import request as http_request

DEFAULT_BASE = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
MAX_FILES = 60


def get_ai_config() -> dict:
    """Token sa číta zo zašifrovanej podoby, stará plaintextová sa migruje."""
    stored = get_setting("ai_token_enc", "")
    token = secure_store.unprotect(stored) if stored else ""
    if not token:
        legacy = str(get_setting("ai_token", "") or "")
        if legacy:
            token = legacy
            save_ai_config(token=legacy)
    return {
        "token": token,
        "base_url": get_setting("ai_base_url", DEFAULT_BASE),
        "model": get_setting("ai_model", DEFAULT_MODEL),
    }


def save_ai_config(token=None, base_url=None, model=None):
    if token is not None:
        token = token.strip()
        save_setting("ai_token_enc", secure_store.protect(token) if token else "")
        save_setting("ai_token", "")
    if base_url is not None:
        save_setting("ai_base_url", base_url.strip() or DEFAULT_BASE)
    if model is not None:
        save_setting("ai_model", model.strip() or DEFAULT_MODEL)


def chat(messages, token=None, base_url=None, model=None, timeout=120) -> str:
    config = get_ai_config()
    token = token or config["token"]
    base_url = (base_url or config["base_url"]).rstrip("/")
    model = model or config["model"]

    if not token:
        raise RuntimeError(tr("Chýba AI token. Vlož ho v AI Builderi."))
    if not base_url:
        raise RuntimeError(tr("Chýba API base URL."))

    allowed = [item.strip() for item in
               str(get_setting("ai_models", "") or "").split(",")
               if item.strip()]
    if allowed and model not in allowed:
        raise RuntimeError(tr(
            "Model {model} nie je povolený. Povolené: {allowed}.",
            model=model, allowed=", ".join(allowed)))
    try:
        max_tokens = int(get_setting("ai_max_tokens", 2048) or 2048)
    except (TypeError, ValueError):
        max_tokens = 2048
    max_tokens = max(64, min(max_tokens, 16384))

    response = http_request(
        "POST",
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": max_tokens,
        },
        timeout=timeout,
    )
    if response.status_code != 200:
        detail = response.text[:500].replace("\n", " ")
        raise RuntimeError(f"AI API HTTP {response.status_code}: {detail}")

    data = response.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError(tr("Neočakávaná odpoveď AI API: {e}", e=e)) from e


SYSTEM_PROMPT = """You are a senior Discord bot engineer.
Return ONLY valid JSON, without markdown fences, in this shape:
{"files": {"relative/path.py": "file content"}, "explanation": "short text"}

Rules:
- Python bots use discord.py 2.x, cogs where useful, and hybrid commands.
- JavaScript bots use discord.js v14.
- Include requirements.txt or package.json, .env.example and README.md.
- Never include a real token. Use DISCORD_TOKEN from the environment.
- Keep files complete and runnable; no placeholders like "TODO implement".
- Respect the user's requested features, language and bot type.
- Maximum 20 files.
"""


def build_messages(user_prompt: str, language: str = "python", history=None):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in (history or [])[-6:]:
        messages.append(item)
    messages.append({
        "role": "user",
        "content": f"Bot language: {language}.\nRequest: {user_prompt}",
    })
    return messages


def extract_project(text: str):
    """Return (files, explanation) or (None, error_text)."""
    if not text:
        return None, tr("AI vrátila prázdnu odpoveď.")

    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None, cleaned

    try:
        data = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        return None, cleaned

    if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
        return None, cleaned

    files = {}
    for name, content in data["files"].items():
        if not isinstance(name, str) or not isinstance(content, str):
            continue
        name = name.replace("\\", "/").lstrip("/")
        if not name or ".." in name.split("/") or ":" in name:
            continue
        if name.startswith(".") and "/" not in name and name not in (".gitignore", ".env.example"):
            continue
        files[name] = content
        if len(files) >= MAX_FILES:
            break

    if not files:
        return None, cleaned
    explanation = str(data.get("explanation") or tr("Projekt je pripravený."))[:4000]
    return files, explanation


def write_project(base_dir: str, project_name: str, files: dict) -> str:
    """Write files below base_dir/project_name, refusing escapes."""
    safe_name = re.sub(r'[<>:"/\\|?*]', "", project_name).strip() or "AIBot"
    root = os.path.abspath(os.path.join(base_dir, safe_name))
    base_abs = os.path.abspath(base_dir)
    if os.path.commonpath([root, base_abs]) != base_abs:
        raise ValueError(tr("Neplatná cieľová cesta projektu."))

    os.makedirs(root, exist_ok=True)
    for relative, content in files.items():
        target = os.path.abspath(os.path.join(root, relative))
        if os.path.commonpath([target, root]) != root:
            continue
        os.makedirs(os.path.dirname(target) or root, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
    return root
