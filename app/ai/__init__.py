"""Everything model-related. Routes only need the names exported here."""

from .analyze import analyze_entry
from .chat import reply
from .compare import compare_with_previous
from .crisis import check_crisis
from .keys import compute_mood_score
from .cache import (
    CachedResult,
    is_fresh,
    recommend_cached,
    recommendations_hash,
    summarize_cached,
    summary_hash,
)
from .i18n_text import text as ai_text
from .ollama import (
    AIError,
    ModelBadOutput,
    ModelBusy,
    ModelUnavailable,
    OllamaClient,
    chat_json,
    chat_text,
    configure_limits,
    start_warm_up,
    warm_up,
)
from .patterns import find_patterns
from .recommendations import recommend
from .schemas import (
    Analysis,
    ChatReply,
    Comparison,
    Patterns,
    Recommendations,
    Summary,
)
from .summary import summarize

__all__ = [
    "AIError",
    "Analysis",
    "ChatReply",
    "Comparison",
    "ModelBadOutput",
    "ModelBusy",
    "CachedResult",
    "ai_text",
    "configure_limits",
    "is_fresh",
    "recommend_cached",
    "recommendations_hash",
    "start_warm_up",
    "summarize_cached",
    "summary_hash",
    "warm_up",
    "ModelUnavailable",
    "OllamaClient",
    "Patterns",
    "Recommendations",
    "Summary",
    "analyze_entry",
    "chat_json",
    "chat_text",
    "check_crisis",
    "compare_with_previous",
    "compute_mood_score",
    "find_patterns",
    "recommend",
    "reply",
    "summarize",
]
