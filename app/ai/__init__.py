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
from .checkin import NoteSuggestion, suggest_emotions_from_note
from .experiments import (
    Experiment,
    ExperimentResult,
    ExperimentText,
    phrase_experiment_result,
    suggest_experiments,
)
from .i18n_text import text as ai_text
from .insights import (
    Insight,
    InsightCard,
    InsightEvidence,
    describe_insights,
    describe_insights_cached,
    insight_template,
    insights_hash,
    phrase_insight,
)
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
from .translate import language_of, translate_texts

__all__ = [
    "language_of",
    "translate_texts",
    "AIError",
    "Analysis",
    "ChatReply",
    "Comparison",
    "ModelBadOutput",
    "ModelBusy",
    "CachedResult",
    "Experiment",
    "ExperimentResult",
    "ExperimentText",
    "Insight",
    "InsightCard",
    "InsightEvidence",
    "NoteSuggestion",
    "describe_insights",
    "describe_insights_cached",
    "insight_template",
    "insights_hash",
    "phrase_experiment_result",
    "phrase_insight",
    "suggest_emotions_from_note",
    "suggest_experiments",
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
