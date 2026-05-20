from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path
from typing import Any, Iterable, List

from enterprise_rag_playwright.config import Settings
from enterprise_rag_playwright.providers.base import LLMProvider
from enterprise_rag_playwright.utils.json_utils import robust_json_loads


class ExternalCliProvider(LLMProvider):
    """Adapter for Claude Code, Codex CLI, GitHub Copilot CLI, or any enterprise CLI agent.

    The adapter never stores API keys. It relies on the CLI's own local authentication/session.
    For maximum compatibility, teams should set EXTERNAL_LLM_COMMAND with placeholders:

        {prompt_file}  temporary file containing system+user prompt
        {model}        optional model name from EXTERNAL_LLM_MODEL

    Example:
        LLM_PROVIDER=claude_cli
        EXTERNAL_LLM_COMMAND=claude -p --output-format text --model {model} < {prompt_file}
    """

    DEFAULT_COMMANDS = {
        "claude_cli": "claude -p --output-format text --model {model} < {prompt_file}",
        "codex_cli": "codex exec --skip-git-repo-check < {prompt_file}",
        "copilot_cli": "copilot -p < {prompt_file}",
        "external_cli": "{prompt_file}",
    }

    def __init__(self, settings: Settings, provider_mode: str = "external_cli"):
        self.settings = settings
        self.provider_mode = provider_mode
        self.timeout = int(settings.external_llm_timeout_seconds or 180)
        self.model = settings.external_llm_model or ("sonnet" if provider_mode == "claude_cli" else "")
        self.command_template = settings.external_llm_command or self.DEFAULT_COMMANDS.get(provider_mode, "")
        if not self.command_template:
            raise ValueError("EXTERNAL_LLM_COMMAND is required for external CLI provider mode")
        self.cwd = Path(settings.external_llm_working_dir).resolve() if settings.external_llm_working_dir else None

    def _run(self, prompt: str) -> str:
        import tempfile

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".prompt.txt", delete=False) as handle:
            handle.write(prompt)
            prompt_file = handle.name
        try:
            command = self.command_template.format(prompt_file=shlex.quote(prompt_file), model=shlex.quote(self.model))
            completed = subprocess.run(
                command,
                shell=True,
                cwd=str(self.cwd) if self.cwd else None,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env=os.environ.copy(),
            )
            if completed.returncode != 0:
                raise RuntimeError(
                    f"External CLI provider failed with exit code {completed.returncode}.\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
                )
            return (completed.stdout or completed.stderr or "").strip()
        finally:
            try:
                Path(prompt_file).unlink(missing_ok=True)
            except Exception:
                pass

    def complete_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
        prompt = (
            "SYSTEM INSTRUCTIONS:\n" + system_prompt.strip() +
            "\n\nUSER TASK:\n" + user_prompt.strip() +
            "\n\nReturn only the requested artifact. Do not modify files unless the prompt explicitly asks for a patch."
        )
        return self._run(prompt)

    def complete_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> Any:
        strict = system_prompt.strip() + "\n\nReturn valid JSON only. No markdown fences."
        return robust_json_loads(self.complete_text(strict, user_prompt, temperature=temperature))

    def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        raise NotImplementedError(
            "External CLI providers do not provide embeddings. Set EMBEDDING_PROVIDER=openai, azure_openai, bedrock_cohere, or local_hash."
        )
