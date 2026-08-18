from crewai import Crew, Process
from agents.teaching_agent import teaching_agent_retrieval
from agents.exercise_agent import run_interactive_session
from pipeline.database import get_all_documents
from pipeline.store_documents import store_document
from pipeline.get_topics import get_topics

import os


def choose_document():
    documents = get_all_documents()
    if not documents:
        raise ValueError("Keine Dokumente in der Datenbank gefunden.")

    print("\n Verfügbare Dokumente:")
    for idx, (doc_id, filename) in enumerate(documents, start=1):
        print(f"{idx}. {filename}")

    while True:
        choice = input("\n Wähle ein Dokument (Nummer): ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(documents): 
            return documents[int(choice) - 1]
        print("Ungültige Eingabe, bitte erneut versuchen.")


def handle_question_task_flow():
    doc_id, doc_filename = choose_document()
    print(f"Ausgewähltes Dokument: {doc_filename} \n")
    get_topics(doc_id)
    dec = input("\n 1. Frage stellen oder 2. Aufgabe bekommen: ").strip()

    if dec == "1":
        teaching_agent_retrieval(doc_id)
    elif dec == "2":
        run_interactive_session();
    else:
        print("Ungültige Eingabe.")


def handle_upload_flow():
    file_path = input("Pfad zur Datei (z.B. /Users/your_name/dokumente/skript.pdf): ").strip()

    if not os.path.isfile(file_path):
        print(f"Datei nicht gefunden: {file_path}")
        return

    ext = os.path.splitext(file_path)[1].lower()
    supported = [".pdf"]  

    if ext not in supported:
        print(f"Dateityp {ext} wird nicht unterstützt. Unterstützt: {', '.join(supported)}")
        return

    print(f"Verarbeite {os.path.basename(file_path)}...")
    store_document(file_path)
    print("Dokument erfolgreich hochgeladen und gespeichert.")


if __name__ == "__main__":
    print("Willkommen bei deinem Tutoring-System! \n" )
    print("Was möchtest du tun?\n")
    dec = input("1. Frage/Aufgabe oder 2. Skript hochladen: ").strip()

    if dec == "1":
        handle_question_task_flow()
    elif dec == "2":
        handle_upload_flow()
    else:
        print("Ungültige Eingabe.")