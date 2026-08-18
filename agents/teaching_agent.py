from crewai import Agent, Task, Crew, Process, LLM
from pipeline.retrieval_tool import retrieve, format_for_prompt
import json
import os
from datetime import datetime


llm = LLM(
    model="ollama/qwen2.5:14b",  
    base_url="http://localhost:11434",
    temperature = 0.2
)

teaching_agent = Agent(
    role="Tutor",
    goal="Erkläre Konzepte klar und ausschließlich mithilfe des bereitgestellten Kontexts.",
    backstory=(
        "Du bist ein strenger universitäter Tutor. "
        "Du verwendest ausschließlich den bereitgestellten Kontext und nutzt niemals dein eigenes Wissen. "
        "Du erfindest niemals Informationen."
        
    ),
    tools=[], 
    llm=llm,
    verbose=True,
)


generate_answer = Task(
    description=(
        "Ein Student hat gefragt:\n\n"
        "{question}\n\n"
        "Verwende AUSSCHLIESSLICH den folgenden Kurskontext:\n\n"
        "{context}\n\n"
        "Wenn der bereitgestellte Kontext die Frage NICHT beantwortet oder das Konzept nicht enthält, "
        "antworte AUSSCHLIESSLICH mit folgendem Satz und nichts anderem: "
        "'Dieses Thema wird im bereitgestellten Kursmaterial nicht behandelt.' "
        "Erfinde in diesem Fall keine Erklärung, auch nicht teilweise."

        "Falls im Kontext enthalten: Schreibe eine klare Erklärung auf Deutsch und achte auf Rechtschreibung. "
        "Gib ein Beispiel, falls im Kursmaterial eines vorhanden ist, aber nur wenn es wirklich passt. "
        "Beantworte ausschließlich die gestellte Frage. "
        "Wenn es mehrere Möglichkeiten gibt, nenne alle. "
        "Überprüfe nach dem Entwurf deiner Antwort erneut die wichtigsten Aussagen und stelle sicher, dass sie im Kontext belegt sind, bevor du die endgültige Antwort gibst. "
        "Gestalte die Antwort gut lesbar und ohne unnötige Symbole. "
        "Schreibe am Anfang einen einleitenden Satz zum Thema. "
        "Erwähne nicht, dass du ein Agent bist oder welche Rolle du hast. "
        
    ),
    expected_output="Eine korrekte, kontextgebundene Erklärung auf Deutsch ohne Wiederholungen.",
    agent=teaching_agent,
)


def teaching_agent_retrieval(doc_id, question: str) -> str:
    crew = Crew(
        agents=[teaching_agent],
        tasks=[generate_answer],
        process=Process.sequential,
    )

    chunks = retrieve(question, doc_id, top_k=5)
    
    context = format_for_prompt(chunks)
    output = crew.kickoff(inputs={"question": question, "context": context})
    return str(output)