import streamlit as st
from session.state import SessionState
from session.flow import (
    generate_mcq_exercise,
    handle_student_mcq_answer,
    generate_open_exercise,
    handle_student_open_answer,
    reveal_answer
)
from agents.evaluation_agent import EvaluationAgent
from agents.hint_agent import HintAgent
from agents.adapters import LABELS
from datetime import datetime



def render_exercise_page(doc_id):
    
    # initialize session and agents once
    if "session" not in st.session_state:
        st.session_state.session = SessionState()

    if "evaluation_agent" not in st.session_state:
        st.session_state.evaluation_agent = EvaluationAgent()

    if "hint_agent" not in st.session_state:
        st.session_state.hint_agent = HintAgent()

    if "mcq" not in st.session_state:
        st.session_state.mcq = None

    if "oq" not in st.session_state:
        st.session_state.oq = None

    if "result" not in st.session_state:
        st.session_state.result = None

    if "show_answer" not in st.session_state:
        st.session_state.show_answer = False

    if "revealed_answer" not in st.session_state:
        st.session_state.revealed_answer = None

    if "exercise_type" not in st.session_state:
        st.session_state.exercise_type = "MCQ"

    if "session_finished" not in st.session_state:
        st.session_state.session_finished = False

    if "selected_labels" not in st.session_state:
        st.session_state.selected_labels = []

    if "final_attempt" not in st.session_state:
        st.session_state.final_attempt = False

    session: SessionState = st.session_state.session
    evaluation_agent: EvaluationAgent = st.session_state.evaluation_agent
    hint_agent: HintAgent = st.session_state.hint_agent


    if st.session_state.session_finished:
        render_session_summary(session)
        return


    #Generate only when no exercise exists
    no_active_question = (
        st.session_state.mcq is None
        and st.session_state.oq is None
    )

    if no_active_question:
        topic = st.text_input("Zu welchem Thema möchtest du eine Übung?", key="topic_input")
        difficulty = st.selectbox("Schwierigkeitsgrad:", ["leicht", "mittel", "schwer"], index=1, key="difficulty_input")
        exercise_type = st.radio("Aufgabentyp:", ["Multiple Choice", "Offene Frage"], horizontal=True, key="exercise_type_input")


        if st.button("Aufgabe generieren",use_container_width=True,) and topic:
            with st.spinner("Frage wird generiert..."):
                if exercise_type == "Multiple Choice":
                    st.session_state.mcq = generate_mcq_exercise(session, doc_id, topic, difficulty)
                    st.session_state.oq = None
                else:
                    st.session_state.oq = generate_open_exercise(session, doc_id, topic, difficulty)
                    st.session_state.mcq = None

                st.session_state.exercise_type = exercise_type
                st.session_state.result = None
                st.session_state.show_answer = False
                st.session_state.revealed_answer = None
                st.session_state.selected_labels = []
                st.rerun()

    #MCQ flow
    if st.session_state.exercise_type == "Multiple Choice":

        mcq = st.session_state.mcq

        if mcq is None:
            return

        st.markdown(f"##### Thema: {mcq.topic}")
        st.markdown(f"##### Schwierigkeitsgrad: {mcq.difficulty}")
        st.markdown(f"### {mcq.question_text}")

        selected_labels = []
        for label in LABELS:
            text = session.current_exercise_options[label]
            if st.checkbox(f"{label}) {text}", key=f"checkbox_{label}"):
                selected_labels.append(label)
        if selected_labels:
            st.session_state.selected_labels = selected_labels
        elif "selected_labels" not in st.session_state:
            st.session_state.selected_labels = []

        if selected_labels:
            st.session_state.selected_labels = selected_labels


        # submit
        if st.button("Antwort abgeben", key="mcq_submit", use_container_width=True,):
            if st.session_state.result is None:
                if not st.session_state.selected_labels:
                    st.warning("Bitte wähle mindestens eine Antwort.")

                else:
                    with st.spinner("Wird bewertet..."):
                        result = handle_student_mcq_answer(
                            state=session,
                            doc_id=doc_id,
                            student_answers=st.session_state.selected_labels,
                            evaluation_agent=evaluation_agent,
                            hint_agent=hint_agent,
                        )

                        st.session_state.result = result
                        if (result["verdict"] != "correct" 
                            and result["hints_remaining"] == 0 
                            and result["hint"] is None):
                            st.session_state.final_attempt = True

        if st.session_state.result is None:
            if st.button(":material/question_exchange: Neue Frage", key="mcq_skip", use_container_width=True,):
                reset_exercise_ui()
                st.rerun()
                
        result = st.session_state.result

        if result is None:
            return

        if result["verdict"] == "correct":
            st.success(":material/check_circle: Richtig!")
            st.markdown(f"**Begründung:** {result['reason']}")

            if st.button("Nächste Frage", key="mcq_next", use_container_width=True,):
                reset_exercise_ui()
                st.rerun()

        else:
            if result["verdict"] == "partial":
                st.warning(":material/check_alert: Teilweise richtig.")
            else:
                st.error(":material/x_circle: Leider falsch.")

            if result["hint"]:
                st.info(
                    f":material/lightbulb_2: Hinweis {session.hint_count}/{session.max_hints}: "
                    f"{result['hint']}"
                )

            # auto-reveal only on final attempt, not when last hint was just shown
            if st.session_state.final_attempt:
                st.session_state.revealed_answer = reveal_answer(session)
                st.session_state.show_answer = True

            if st.session_state.show_answer:
                revealed = st.session_state.revealed_answer

                st.markdown("**Richtige Antwort(en):**")
                st.write(revealed["correct_answer_text"])

                st.markdown("**Begründung:**")
                st.write(revealed["full_explanation"])

            col1, col2, col3 = st.columns(3)

            with col1:

                if not st.session_state.show_answer:

                    if st.button(":material/repeat: Nochmal versuchen", key="mcq_retry", use_container_width=True):
                        st.session_state.result = None
                        st.session_state.selected_labels = []

                        st.rerun()

            with col2:

                if (result["hints_remaining"] > 0 and not st.session_state.show_answer):

                    if st.button(
                        f":material/lightbulb_2: Hinweis ({result['hints_remaining']})",
                        key="mcq_hint",
                        use_container_width=True,
                    ):

                        st.session_state.result = handle_student_mcq_answer(
                            state=session,
                            doc_id=doc_id,
                            student_answers=st.session_state.selected_labels,
                            evaluation_agent=evaluation_agent,
                            hint_agent=hint_agent,
                        )

                        st.rerun()

            with col3:

                if not st.session_state.show_answer:
                    if st.button(
                        ":material/visibility: Antwort zeigen",
                        key="mcq_show",
                        use_container_width=True,
                    ):
                        st.session_state.revealed_answer = reveal_answer(session)
                        st.session_state.show_answer = True

                        st.rerun()

                else:
                    if st.button(
                        "Nächste Frage",
                        key="mcq_next_after_show",
                        use_container_width=True,
                    ):

                        reset_exercise_ui()
                        st.rerun()

        if st.session_state.result is not None:
            st.divider()
            col_next, col_end = st.columns(2)
            with col_next:
                if st.button(":material/question_exchange: Neue Frage", key="mcq_new_question", use_container_width=True,): 
                    reset_exercise_ui()
                    st.rerun()
            with col_end:
                if st.button(":material/exit_to_app: Sitzung beenden", key="mcq_end_session", use_container_width=True,):  
                    st.session_state.session_finished = True
                    st.rerun()

    #Open question flow
    else:
        oq = st.session_state.oq

        if oq is None:
            return
        st.markdown(f"##### Thema: {oq.topic}")
        st.markdown(f"##### Schwierigkeitsgrad: {oq.difficulty}")
        st.markdown(f"### {oq.question_text}")

        student_answer = st.text_area(
            "Deine Antwort:",
            height=150
        )

        if st.button("Antwort abgeben", key="oq_submit", use_container_width=True,):
            if st.session_state.result is None:
                if not student_answer.strip():
                    st.warning("Bitte gib eine Antwort ein.")

                else:
                    with st.spinner("Wird bewertet..."):
                        result = handle_student_open_answer(
                            state=session,
                            doc_id=doc_id,
                            student_answer=student_answer,
                            evaluation_agent=evaluation_agent,
                            hint_agent=hint_agent,
                        )

                        st.session_state.result = result
                        if (result["verdict"] != "correct" and result["hints_remaining"] == 0 and result["hint"] is None):
                            st.session_state.final_attempt = True

        if st.session_state.result is None:
            if st.button(":material/question_exchange: Neue Frage", key="oq_skip", use_container_width=True,):
                reset_exercise_ui()
                st.rerun()

        result = st.session_state.result

        if result is None:
            return

        if result["verdict"] == "correct":
            st.success(":material/check_circle: Alle Punkte abgedeckt!")

        elif result["verdict"] == "partial":
            st.warning(
                f":material/check_alert: Teilweise richtig — "
                f"{len(result['points_covered'])} von {len(result['points_covered']) + len(result['points_missed'])} Punkten abgedeckt."
            )

        else:
            st.error(":material/x_circle: Leider noch nicht ausreichend.")

        if result["points_covered"]:
            st.markdown("**Abgedeckt:**")

            for p in result["points_covered"]:
                st.markdown(f"- {p}")

        if result["hint"]:
            st.info(
                f":material/lightbulb_2: Hinweis {session.hint_count}/{session.max_hints}: "
                f"{result['hint']}"
            )

        # auto-reveal when no hints left and still wrong
        if st.session_state.final_attempt:
            st.session_state.revealed_answer = reveal_answer(session)
            st.session_state.show_answer = True

        if st.session_state.show_answer:
            revealed = st.session_state.revealed_answer
            st.markdown("**Wichtige Punkte:**")

            for p in revealed["rubric_points"]:
                st.markdown(f"- {p}")

            st.markdown("**Erklärung:**")
            st.text(revealed["full_explanation"])

        col1, col2, col3 = st.columns(3)

        with col1:

            if (result["verdict"] != "correct" and not st.session_state.show_answer):

                if st.button(
                    ":material/repeat: Nochmal versuchen",
                    key="oq_retry",
                    use_container_width=True,
                ):

                    st.session_state.result = None
                    st.rerun()

        with col2:

            if (result["hints_remaining"] > 0 and not st.session_state.show_answer):

                if st.button(
                    f":material/lightbulb_2: Hinweis ({result['hints_remaining']} verbleibend)",
                    key="oq_hint",
                    use_container_width=True,
                ):

                    st.session_state.result = handle_student_open_answer(
                        state=session,
                        doc_id=doc_id,
                        student_answer=student_answer,
                        evaluation_agent=evaluation_agent,
                        hint_agent=hint_agent,
                    )

                    st.rerun()

        with col3:

            if not st.session_state.show_answer:
                if st.button(
                    ":material/visibility: Antwort zeigen",
                    key="oq_show",
                    use_container_width=True,
                ):
                    st.session_state.revealed_answer = reveal_answer(session)
                    st.session_state.show_answer = True

                    st.rerun()

            else:
                if st.button(
                    "Nächste Frage",
                    key="oq_next_after_show",
                    use_container_width=True,
                ):

                    reset_exercise_ui()
                    st.rerun()

        if st.session_state.result is not None:
            st.divider()
            col_next, col_end = st.columns(2)
            with col_next:
                if st.button(":material/question_exchange: Neue Frage", key="oq_new_question", use_container_width=True,):  
                    reset_exercise_ui()
                    st.rerun()
            with col_end:
                if st.button(":material/exit_to_app: Sitzung beenden", key="oq_end_session", use_container_width=True,): 
                    st.session_state.session_finished = True
                    st.rerun()


def reset_exercise_ui():

    st.session_state.mcq = None
    st.session_state.oq = None
    st.session_state.result = None
    st.session_state.show_answer = False
    st.session_state.revealed_answer = None
    st.session_state.selected_labels = []
    st.session_state.final_attempt = False


def render_session_summary(session):

    st.subheader(":material/sports_score: Sitzungsübersicht")

    summary = session.get_summary()

    session_start = datetime.fromisoformat(summary['session_start'])

    st.write(
        f"Gestartet: {session_start.strftime('%Y-%m-%d %H:%M:%S')}"
    )

    st.write(
        f"Übungen bearbeitet: {summary['exercise_count']}"
    )

    st.markdown("### Themen")

    for topic in summary["covered_topics"]:
        st.write(f"- {topic}")

    st.markdown("### Ergebnisse")

    for topic, score in summary["scores"].items():
        st.write(
            f"- {topic}: {int(score * 100)}%"
        )

    if summary["weak_topics"]:
        st.markdown("### Empfehlung")
        st.write(
            "Diese Themen könnten noch geübt werden:"
        )
        for topic in summary["weak_topics"]:
            st.write(f"- {topic}")

    else:
        st.success(
            "Alle Themen wurden gut beherrscht!"
        )

    if st.button("Neue Sitzung starten", use_container_width=True,):
        st.session_state.session = SessionState()
        st.session_state.session_finished = False
        reset_exercise_ui()
        st.session_state.exercise_type = "MCQ"
        st.rerun()