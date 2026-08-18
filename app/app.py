import streamlit as st
from pipeline.database import get_all_documents, delete_document
from pipeline.get_topics import get_topics
from pipeline.store_documents import store_document
from agents.teaching_agent import teaching_agent_retrieval
import os
from style import apply_styles
from app_exercise import render_exercise_page
from app_teaching import render_teaching_page

apply_styles()

st.header("Tutor System")

# initialize mode only if not already set
if "mode" not in st.session_state:
    st.session_state.mode = None

col1, col2, col3 = st.columns(3)
with col1:
    if st.button(":material/contact_support: Lernen", use_container_width=True, key="learning"):
        st.session_state.mode = "Lernen"
with col2:
    if st.button(":material/ballot: Übungen", use_container_width=True, key="exercise"):
        st.session_state.mode = "Übungen"
with col3:
    if st.button(":material/upload_file: Skript", use_container_width=True, key="script"):
        st.session_state.mode = "Skript"


mode = st.session_state.mode
if mode == None:
    st.subheader("Willkommen!")


#Upload flow
elif mode == "Skript":
    st.subheader("Skript hochladen")
    uploaded_file = st.file_uploader("PDF hochladen", type=["pdf"])

    if uploaded_file:
        if st.button("Hochladen"):
            with st.spinner("Dokument wird verarbeitet..."):
                os.makedirs("data", exist_ok=True)
                save_path = f"data/{uploaded_file.name}"
                with open(save_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                store_document(save_path)
            st.success(f"'{uploaded_file.name}' erfolgreich gespeichert!")

    st.divider()
    st.subheader("Skript löschen")
    documents = get_all_documents()
    if documents:
        doc_names = [filename for _, filename in documents]
        to_delete = st.selectbox("Dokument auswählen:", doc_names, key="delete_doc_select")
        doc_id = documents[doc_names.index(to_delete)][0]

        if st.button(":material/delete: Löschen", use_container_width=True):
            st.session_state.confirm_delete = doc_id
            st.session_state.confirm_delete_name = to_delete

        if st.session_state.get("confirm_delete") == doc_id:
            st.warning(f"Bist du sicher, dass du **'{to_delete}'** löschen möchtest? Diese Aktion kann nicht rückgängig gemacht werden.")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Ja", key="confirm_yes", use_container_width=True):
                    delete_document(doc_id)
                    st.session_state.confirm_delete = None
                    st.session_state.confirm_delete_name = None
                    st.success(f"'{to_delete}' wurde gelöscht.")
                    st.rerun()
            with col2:
                if st.button("Abbrechen", key="confirm_no", use_container_width=True):
                    st.session_state.confirm_delete = None
                    st.session_state.confirm_delete_name = None
                    st.rerun()


#Learn flow
elif mode == "Lernen":
    render_teaching_page()

#exercise flow
elif mode == "Übungen":
    documents = get_all_documents()
    if not documents:
        st.warning("Keine Dokumente gefunden. Bitte zuerst ein Skript hochladen.")
        st.stop()

    no_active_question = (
        st.session_state.get("mcq") is None
        and st.session_state.get("oq") is None
    )

    if no_active_question:
        doc_names = [filename for _, filename in documents]
        selected = st.selectbox("Dokument wählen:", doc_names, key="uebung_doc_select")
        doc_id = documents[doc_names.index(selected)][0]
        st.session_state.current_doc_id = doc_id

        with st.expander("Themen im Dokument anzeigen"):
            topics = get_topics(doc_id)
            st.markdown(topics)
    else:
        doc_id = st.session_state.current_doc_id

    render_exercise_page(doc_id)