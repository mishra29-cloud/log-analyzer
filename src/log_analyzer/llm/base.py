"""
Base LLM client interface.

Every LLM provider (OpenAI, Anthropic, Ollama) implements this
interface. The rest of the application doesn't know or care
which provider is behind it — it just calls client.summarize().

This is the Strategy Pattern: swap providers without changing
any application code.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class AnalysisResult:
    """What the LLM returns after analyzing a log."""
    category: str        # "database_error", "test_failure", "dependency", etc.
    root_cause: str      # One-sentence explanation
    details: str         # Detailed analysis
    suggested_fix: str   # What to do about it
    confidence: str      # "high", "medium", "low"
    model_used: str      # Which model produced this
    tokens_used: int     # For cost tracking


class BaseLLMClient(ABC):
    """
    Abstract base class for LLM providers.

    To add a new provider (e.g., Google Gemini), create a new class
    that inherits from this and implements summarize_log().
    That's it — no other code changes needed.
    """

    @abstractmethod
    def summarize_log(self, error_region: str, context: dict = None) -> AnalysisResult:
        """
        Analyze a log's error region and return a structured summary.

        Args:
            error_region: The pre-processed error text (from log_parser.py)
            context: Optional metadata (job name, build number, etc.)

        Returns:
            AnalysisResult with category, root cause, fix, etc.
        """
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider is configured and reachable."""
        ...
