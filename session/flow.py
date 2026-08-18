from agents.exercise_agent import create_multiple_choice_question, create_open_question
from agents.hint_agent import HintAgent
from agents.evaluation_agent import EvaluationAgent
from agents.adapters import mcq_to_options_dict, mcq_correct_options, get_context_for_exercise
from session.state import SessionState
from difflib import SequenceMatcher

def exercise_too_similar(new_question: str, previous_questions: list, threshold: float = 0.7) -> bool:
    return any(
        SequenceMatcher(None, new_question.lower(), prev.lower()).ratio() > threshold
        for prev in previous_questions
    )

def _generate_non_repeating(create_fn, topic: str, attempted_this_round: list, max_attempts: int = 3):
    """
    Shared retry loop to prevent generation of too similar/same exercises. Used by both MCQ and open-question
    generation.

    Args:
        create_fn: takes the current attempted_this_round list and
                   returns a freshly generated exercise object (must have .question_text)
        topic: used only for the warning message if all attempts still collide
        attempted_this_round: mutated in place - grows with each rejected attempt
        max_attempts: retry ceiling

    Returns:
        the generated exercise object (MultipleChoiceQuestion or OpenQuestion)
    """
    exercise = create_fn(attempted_this_round)

    attempts = 1
    while exercise_too_similar(exercise.question_text, attempted_this_round) and attempts < max_attempts:
        attempted_this_round.append(exercise.question_text)
        exercise = create_fn(attempted_this_round)
        attempts += 1

    if exercise_too_similar(exercise.question_text, attempted_this_round):
        print(f"WARNING: exercise for topic '{topic}' still similar to a recent question "
              f"after {attempts} attempts - accepting anyway: {exercise.question_text!r}")

    return exercise

def generate_mcq_exercise(state: SessionState, doc_id, topic: str, difficulty: str = "mittel"):
    """Generates a new MC exercise, avoiding recent repeats, and loads it into session state."""
    previous_questions = state.get_recent_questions(topic, limit=10)
    attempted_this_round = list(previous_questions)

    mcq = _generate_non_repeating(
        create_fn=lambda attempted: create_multiple_choice_question(doc_id, topic, difficulty, attempted),
        topic=topic,
        attempted_this_round=attempted_this_round,
    )
    
    options = mcq_to_options_dict(mcq)
    correct = mcq_correct_options(mcq)
    state.set_mcq_exercise(mcq, options, correct)

    return mcq

def handle_student_mcq_answer(
        state: SessionState,
        doc_id,
        student_answers: list,
        evaluation_agent: EvaluationAgent,
        hint_agent: HintAgent
) -> dict:
    """
    Evaluates the student's answer. If incorrect/partial and hints remain,
    also generates a hint. Returns a dict with verdict, reason, and hint (if any).
    """
    context = get_context_for_exercise(state.current_topic, doc_id)

    result = evaluation_agent.evaluate_multiple_choice(
        question=state.current_exercise_question,
        options=state.current_exercise_options,
        correct_options=state.current_exercise_correct,
        student_answers=student_answers,
        context=context,
    )

    state.add_result(state.current_topic, result["verdict"], hints_used=state.hint_count)

    hint = None

    if result["verdict"] != "correct" and state.hint_count < state.max_hints:
        state.hint_count += 1
        hint = hint_agent.give_hint_mcq(
            question=state.current_exercise_question,
            options=state.current_exercise_options,
            correct_options=state.current_exercise_correct,
            missed=result["missed"],
            wrong=result["wrong"],
            hint_number=state.hint_count,
            context=context,
        )

    final_attempt = result["verdict"] != "correct" and state.hint_count >= state.max_hints
    
    return {
        "verdict": result["verdict"],
        "reason": result["reason"],
        "missed": result["missed"],
        "wrong": result["wrong"],
        "hint": hint,
        "hints_remaining": state.max_hints - state.hint_count,
        "final_attempt": final_attempt,
        "full_explanation": state.current_exercise_explanation if final_attempt else None,
    }

def generate_open_exercise(state: SessionState, doc_id, topic: str, difficulty: str = "mittel"):
    """Generates a new open-answer exercise, avoiding recent repeats, and loads it into session state."""

    previous_questions = state.get_recent_questions(topic, limit=10)
    attempted_this_round = list(previous_questions)

    oq = _generate_non_repeating(
        create_fn=lambda attempted: create_open_question(doc_id, topic, difficulty, attempted),
        topic=topic,
        attempted_this_round=attempted_this_round,
    )

    state.set_open_exercise(oq)

    return oq

def handle_student_open_answer(
        state: SessionState,
        doc_id,
        student_answer: str,
        evaluation_agent: EvaluationAgent,
        hint_agent: HintAgent
) -> dict:
    """
    Evaluates the student's open-ended answer against the exercise's rubric.
    If not fully correct and hints remain, also generates a hint covering the
    still-missing rubric points. Returns a dict with verdict, reason, and hint (if any).
    """

    context = get_context_for_exercise(state.current_topic, doc_id)

    result = evaluation_agent.evaluate_open_question(
        question=state.current_exercise_question,
        rubric_points=state.current_exercise_rubric,
        student_answer=student_answer,
        context=context,
    )

    state.add_result(state.current_topic, result["verdict"], hints_used=state.hint_count, points=result["coverage_ratio"])

    hint = None

    if result["verdict"] != "correct" and state.hint_count < state.max_hints:
        state.hint_count += 1
        hint = hint_agent.give_hint_open_question(
            question=state.current_exercise_question,
            points_missed=result["points_missed"],
            hint_number=state.hint_count,
            context=context,
        )

    final_attempt = result["verdict"] != "correct" and state.hint_count >= state.max_hints

    return {
        "verdict": result["verdict"],
        "reason": result["reason"],
        "points_covered": result["points_covered"],
        "points_missed": result["points_missed"],
        "coverage_ratio": result["coverage_ratio"],
        "hint": hint,
        "hints_remaining": state.max_hints - state.hint_count,
        "final_attempt": final_attempt,
        "full_explanation": state.current_exercise_explanation if final_attempt else None,
    }

def reveal_answer(state: SessionState) -> dict:
    """
    Immediately reveals the correct answer and explanation for the current
    exercise, without requiring the student to attempt it. Records the
    result as "revealed" (worth 0 points)
    """
    state.add_result(state.current_topic, "revealed", hints_used=state.hint_count)

    correct_answer_text = None
    if state.current_exercise_correct is not None:
        correct_answer_text = "; ".join(
            f"{letter}) {state.current_exercise_options[letter]}"
            for letter in sorted(state.current_exercise_correct)
        )

    return {
        "verdict": "revealed",
        "correct_answer_text": correct_answer_text, # None for open questions
        "full_explanation": state.current_exercise_explanation,
        "rubric_points": state.current_exercise_rubric, # None for mcq
    }