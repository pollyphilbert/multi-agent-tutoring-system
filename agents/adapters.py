from agents.exercise_agent import MultipleChoiceQuestion
from pipeline.retrieval_tool import retrieve, format_for_prompt

LABELS = ["A", "B", "C", "D"]


def mcq_to_options_dict(mcq: MultipleChoiceQuestion) -> dict:
    """Converts exercise_agent's unlabeled options list into the labeled dict
    HintAgent/EvaluationAgent expect."""
    return {label: text for label, text in zip(LABELS, mcq.options)}


def mcq_correct_options(mcq: MultipleChoiceQuestion) -> list:
    """Converts exercise_agent's single index into the letter-list format
    HintAgent/EvaluationAgent expect (supports multi-answer questions later too)."""
    return [LABELS[i] for i in mcq.correct_option_indices]


def get_context_for_exercise(topic: str, doc_id, top_k: int = 5) -> str:
    """Re-retrieves context for hint/evaluation agents, since exercise_agent's
    internal chunk text isn't preserved on the MCQ object - only headings are."""
    results = retrieve(topic, doc_id, top_k=top_k)
    return format_for_prompt(results)