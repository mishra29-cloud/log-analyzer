"""
Ollama LLM client for log analysis.

Ollama runs models locally — no API key, no cost, no internet needed.
It exposes an HTTP API at localhost:11434.
"""

import json
import requests
from pathlib import Path
from .base import BaseLLMClient, AnalysisResult


class OllamaClient(BaseLLMClient):

    def __init__(self, base_url: str = "http://localhost:11434",
                 model: str = "llama3.2"):
        self.base_url = base_url.rstrip("/")
        self.model = model

        prompt_path = Path(__file__).parent.parent / "prompts" / "analyze.txt"
        self.prompt_template = prompt_path.read_text()

    def _extract_json(self, text: str) -> dict | None:
        """Extract JSON from LLM response, handling common issues."""
        clean = text.strip()

        # Strip markdown code fences
        if "```json" in clean:
            clean = clean.split("```json")[1].split("```")[0].strip()
        elif "```" in clean:
            parts = clean.split("```")
            if len(parts) >= 3:
                clean = parts[1].strip()

        # Try parsing directly
        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            pass

        # Find JSON object in text
        if "{" in clean:
            start = clean.index("{")
            # Find the last } if it exists
            if "}" in clean[start:]:
                end = clean.rindex("}") + 1
                try:
                    return json.loads(clean[start:end])
                except json.JSONDecodeError:
                    pass

            # JSON is truncated — try to fix it
            # Take everything from first { to end of text
            partial = clean[start:]

            # Close any open strings and add missing braces
            # Count unclosed braces
            brace_count = partial.count("{") - partial.count("}")

            # If the last line is truncated mid-value, close the string
            if partial.rstrip().endswith('"') or partial.rstrip()[-1:].isalpha():
                partial = partial.rstrip()
                if not partial.endswith('"'):
                    partial += '"'

            # Add missing closing braces
            partial += "}" * brace_count

            try:
                return json.loads(partial)
            except json.JSONDecodeError:
                pass

        return None

    def summarize_log(self, error_region: str, context: dict = None) -> AnalysisResult:
        """Send error region to local Ollama model and parse the response."""

        prompt = self.prompt_template.replace("{error_region}", error_region)

        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                        "num_predict": 500,
                    },
                },
                timeout=120,
            )
        except requests.ConnectionError:
            return AnalysisResult(
                category="unknown",
                root_cause="Cannot connect to Ollama",
                details="Ollama is not running at " + self.base_url,
                suggested_fix="Start Ollama: ollama serve",
                confidence="low",
                model_used=self.model,
                tokens_used=0,
            )

        if response.status_code != 200:
            return AnalysisResult(
                category="unknown",
                root_cause=f"Ollama returned status {response.status_code}",
                details=response.text[:500],
                suggested_fix="Check if Ollama is running: ollama list",
                confidence="low",
                model_used=self.model,
                tokens_used=0,
            )

        data = response.json()
        response_text = data.get("response", "").strip()
        tokens_used = data.get("eval_count", 0) + data.get("prompt_eval_count", 0)

        parsed = self._extract_json(response_text)

        if parsed is None:
            return AnalysisResult(
                category="unknown",
                root_cause=response_text[:200] if response_text else "Empty response",
                details=response_text[:500] if response_text else "No content",
                suggested_fix="Review the raw log manually",
                confidence="low",
                model_used=f"ollama/{self.model}",
                tokens_used=tokens_used,
            )

        return AnalysisResult(
            category=parsed.get("category", "unknown"),
            root_cause=parsed.get("root_cause", "Unknown"),
            details=parsed.get("details", ""),
            suggested_fix=parsed.get("suggested_fix", ""),
            confidence=parsed.get("confidence", "low"),
            model_used=f"ollama/{self.model}",
            tokens_used=tokens_used,
        )

    def is_available(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if resp.status_code != 200:
                return False
            models = [m["name"] for m in resp.json().get("models", [])]
            return any(self.model in m for m in models)
        except requests.ConnectionError:
            return False
