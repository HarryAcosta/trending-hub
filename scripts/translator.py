"""
Pluggable translation module for PulseTech multilingual pipeline.
Supports DeepL (DEEPL_API_KEY) and OpenAI (OPENAI_API_KEY) via Python stdlib,
with a graceful, clearly marked mock fallback when no API key is configured.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Tuple

LANG_NAMES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
}


class Translator:
    def __init__(self) -> None:
        self.deepl_key = os.environ.get("DEEPL_API_KEY", "").strip()
        self.openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
        self.openai_model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
        self.local_app_url = os.environ.get("TRANSLATION_APP_URL", "http://127.0.0.1:8001/api/translate").strip()

    @property
    def active_provider(self) -> str:
        if self.deepl_key:
            return "deepl"
        if self.openai_key:
            return "openai"
        if self._local_app_available():
            return "python-translation-app"
        return "mock"

    def _local_app_available(self) -> bool:
        try:
            health_url = self.local_app_url.rsplit("/api/translate", 1)[0] + "/health"
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                return resp.status == 200
        except Exception:
            return False

    def translate(self, text: str, source_lang: str, target_lang: str, is_markdown: bool = False) -> Tuple[str, str]:
        """
        Translate text from source_lang to target_lang.
        Returns (translated_text, mode) where mode is 'Original', 'API', or 'Mock'.
        """
        if not text.strip() or source_lang == target_lang:
            return text, "Original"

        if self.deepl_key:
            try:
                return self._translate_deepl(text, source_lang, target_lang), "API"
            except Exception as exc:
                print(f"[translator] DeepL failed ({exc}); falling back.")

        if self.openai_key:
            try:
                return self._translate_openai(text, source_lang, target_lang, is_markdown), "API"
            except Exception as exc:
                print(f"[translator] OpenAI failed ({exc}); falling back.")

        if self.local_app_url:
            try:
                return self._translate_local_app(text, source_lang, target_lang, is_markdown), "API"
            except Exception:
                pass

        return self._translate_mock(text, target_lang, is_markdown), "Mock"

    def _translate_local_app(self, text: str, source_lang: str, target_lang: str, is_markdown: bool) -> str:
        body = {
            "text": text,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "is_markdown": is_markdown,
        }
        req = urllib.request.Request(
            self.local_app_url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["translated_text"]

    def _translate_deepl(self, text: str, source_lang: str, target_lang: str) -> str:
        endpoint = (
            "https://api-free.deepl.com/v2/translate"
            if self.deepl_key.endswith(":fx")
            else "https://api.deepl.com/v2/translate"
        )
        payload = urllib.parse.urlencode(
            {
                "text": text,
                "source_lang": source_lang.upper(),
                "target_lang": target_lang.upper(),
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={
                "Authorization": f"DeepL-Auth-Key {self.deepl_key}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["translations"][0]["text"]

    def _translate_openai(self, text: str, source_lang: str, target_lang: str, is_markdown: bool) -> str:
        target_name = LANG_NAMES.get(target_lang, target_lang)
        style = "Preserve all Markdown syntax (headings, lists, bold, links) exactly." if is_markdown else "Return only the translated text."
        body = {
            "model": self.openai_model,
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": f"You are a professional technical editor translating into natural, SEO-friendly {target_name}. {style}",
                },
                {"role": "user", "content": text},
            ],
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.openai_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()

    def _translate_mock(self, text: str, target_lang: str, is_markdown: bool) -> str:
        tag = f"[{target_lang.upper()}]"
        if not is_markdown:
            return f"{tag} {text}"

        translated_lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                translated_lines.append("")
            elif stripped.startswith("### "):
                translated_lines.append(f"### {tag} {stripped[4:]}")
            elif stripped.startswith("## "):
                translated_lines.append(f"## {tag} {stripped[3:]}")
            elif stripped.startswith("# "):
                translated_lines.append(f"# {tag} {stripped[2:]}")
            elif stripped.startswith("- "):
                translated_lines.append(f"- {tag} {stripped[2:]}")
            elif stripped.startswith("> "):
                translated_lines.append(f"> {tag} {stripped[2:]}")
            else:
                translated_lines.append(f"{tag} {line}")
        return "\n".join(translated_lines)
