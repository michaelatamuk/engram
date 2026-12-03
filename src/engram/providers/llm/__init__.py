"""Chat, streaming and speech-to-text over one OpenAI-compatible endpoint."""

from __future__ import annotations

from .chat import chat, chat_stream
from .transcribe import transcribe

__all__ = ["chat", "chat_stream", "transcribe"]
