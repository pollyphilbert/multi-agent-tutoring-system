import streamlit as st
from pipeline.database import get_all_documents
from pipeline.get_topics import get_topics
from agents.teaching_agent import teaching_agent_retrieval


def render_teaching_page():

    # initialize state
    if "teaching_answer" not in st.session_state:
        st.session_state.teaching_answer = None
    if "current_question" not in st.session_state:
        st.session_state.current_question = None
    if "current_doc_id" not in st.session_state:
        st.session_state.current_doc_id = None

    documents = get_all_documents()
    if not documents:
        st.warning("Keine Dokumente gefunden. Bitte zuerst ein Skript hochladen.")
        st.stop()

    no_active_answer = st.session_state.teaching_answer is None

    if no_active_answer:
        doc_names = [filename for _, filename in documents]
        selected = st.selectbox("Dokument wählen:", doc_names, key="lernen_doc_select")
        doc_id = documents[doc_names.index(selected)][0]
        st.session_state.current_doc_id = doc_id

        with st.expander("Themen im Dokument anzeigen"):
            topics = get_topics(doc_id)
            st.markdown(topics)

        question = st.text_input("Deine Frage:", key="lernen_question")

        if st.button("Fragen") and question:
            st.session_state.current_question = question
            with st.spinner("Antwort wird generiert..."):
                answer = teaching_agent_retrieval(doc_id, question)
                st.session_state.teaching_answer = answer
            st.rerun()

    else:
        st.markdown(f"**Frage:** {st.session_state.current_question}")
        st.markdown("### Antwort")
        st.write(st.session_state.teaching_answer)

        st.divider()
        if st.button("Neue Frage", key="lernen_new"):
            st.session_state.teaching_answer = None
            st.session_state.current_question = None
            st.rerun()