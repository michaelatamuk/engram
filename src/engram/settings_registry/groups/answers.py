"""Answer settings."""

from __future__ import annotations

from ..types import Setting

ANSWERS_SETTINGS: tuple[Setting, ...] = (
    Setting(
        key="answers.model",
        field="llm_model",
        label="Answer model",
        help="The model that writes answers and summaries.",
        group="Answers",
        kind="text",
        default="qwen2.5:14b",
        env="ENGRAM_LLM_MODEL",
    ),
    Setting(
        key="answers.endpoint",
        field="llm_base_url",
        label="Answer service address",
        help="Where the answer model runs.",
        group="Answers",
        level="advanced",
        kind="text",
        default="http://localhost:11434/v1",
        env="ENGRAM_LLM_BASE_URL",
    ),
    Setting(
        key="answers.api_key",
        field="llm_api_key",
        label="Answer service key",
        help="Only needed when the service asks for one.",
        group="Answers",
        level="advanced",
        kind="secret",
        default="ollama",
        env="ENGRAM_LLM_API_KEY",
        secret=True,
    ),
    Setting(
        key="answers.length",
        field="answer_length",
        label="Answer length",
        help="Short answers cite less; long answers explain more.",
        group="Answers",
        kind="choice",
        choices=("short", "medium", "long"),
        default="medium",
        env="ENGRAM_ANSWER_LENGTH",
    ),
    Setting(
        key="answers.language",
        field="answer_language",
        label="Language of answers",
        help="Keep answers in one language, or follow the question.",
        group="Answers",
        kind="choice",
        choices=("auto", "english", "russian", "spanish", "german", "french"),
        default="auto",
        env="ENGRAM_ANSWER_LANGUAGE",
    ),
    Setting(
        key="answers.voice_model",
        field="stt_model",
        label="Voice-to-text model",
        help="Used when you record a note in the browser.",
        group="Answers",
        level="advanced",
        kind="text",
        default="whisper-1",
        env="ENGRAM_STT_MODEL",
    ),
)
