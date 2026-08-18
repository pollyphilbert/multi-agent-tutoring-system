from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from crewai import Agent, Task, Crew, Process, LLM
from pipeline.retrieval_tool import retrieve, format_for_prompt


llm = LLM(model="ollama/gemma3:12b", base_url="http://localhost:11434")



class MultipleChoiceQuestion(BaseModel):
    topic: str
    difficulty: str
    question_text: str
    options: List[str]
    correct_option_indices: List[int]
    explanation_of_answer: Optional[str] = None
    based_on: Optional[str] = Field(
        default=None, description="Heading-Pfad(e) der Chunks, auf denen die Frage basiert"
    )

    @field_validator("options")
    @classmethod
    def check_four_options(cls, v: List[str]) -> List[str]:
        if len(v) != 4:
            raise ValueError("Es müssen genau 4 Antwortoptionen vorhanden sein.")
        return v

    @field_validator("correct_option_indices")
    @classmethod
    def check_index_range(cls, v: List[int]) -> List[int]:
        for i in v:
            if not (0 <= i <= 3):
                raise ValueError("Alle Werte in correct_option_indices müssen zwischen 0 und 3 liegen.")
        return v

    @field_validator("correct_option_indices")
    @classmethod
    def check_right_answers(cls, v: List[int]) -> List[int]:
        if len(set(v)) != len(v):
            raise ValueError("correct_option_indices darf keine doppelten Werte enthalten.")
        if not (1 <= len(v) <= 3):
            raise ValueError("Es müssen zwischen 1 und 3 Antworten korrekt sein.")
        return v

class OpenQuestion(BaseModel): 
    topic: str 
    difficulty: str 
    question_text: str 
    explanation_of_answer: str 
    based_on: Optional[str] = Field(default=None, description="Heading-Pfad(e) der Chunks, auf denen die Frage basiert") 

    rubric_points: List[str]

    @field_validator("question_text")
    @classmethod
    def check_if_question(cls, v: str) -> str: 
        if v.strip() == "" : 
            raise ValueError("Es muss eine Frage ausgegeben werden. ") 
        return v 
    
    @field_validator("rubric_points") 
    @classmethod 
    def check_if_count(cls, v: List[str]) -> List[str]: 
        if not (2 <= len(v) <= 4): 
            raise ValueError("Die Rubrik muss zwischen 2 und 4 Punkte enthalten.") 
        return v
        


exercise_agent = Agent(
    role="Aufgabenersteller-Experte",
    goal=(
        "Erstelle ausschließlich aus Chunks der Wissensdatenbank faire, klare Prüfungsaufgaben - "
        "entweder Multiple-Choice-Fragen mit genau 4 Antwortoptionen (1 bis 3 davon korrekt) oder "
        "offene Fragen mit einer zugehörigen Bewertungsrubrik."
    ),
    backstory=(
        """Du bist ein erfahrener Prüfungsersteller an einer deutschen Universität. Du durchsuchst 
        zuerst mit dem Tool 'search_knowledge_base' die Wissensdatenbank nach relevanten Chunks zum 
        gewünschten Thema und erstellst dann AUSSCHLIESSLICH auf Basis dieser Chunks eine faire Prüfungsaufgabe. 
        Du erfindest keine Fakten, die nicht in den gefundenen Chunks stehen.

        Falls eine Multiple-Choice-Frage verlangt wird: Es kann eine, zwei oder drei richtige Antworten 
        geben - die falschen Antworten müssen plausibel klingen, dürfen aber nicht absurd sein.

        Falls eine offene Frage verlangt wird: Du formulierst eine echte offene Frage (z.B. mit 'Wie...', 
        'Erkläre...', 'Was passiert, wenn...') statt einer Frage im Multiple-Choice-Stil, und ergänzt 
        konkrete, überprüfbare Kernpunkte, die eine korrekte Antwort abdecken sollte, statt 
        Antwortoptionen zur Auswahl zu stellen."""
    ),
    tools=[],
    verbose=True,
    allow_delegation=False,
    llm=llm,
)



def build_mc_task(topic: str, difficulty: str, previous_questions: List[str], context: str) -> Task:
    avoid_block = ""
    if previous_questions:
        avoid_liste = "\n".join(f"- {q}" for q in previous_questions)
        avoid_block = (
            "\n\nWICHTIG: Diese Fragen wurden dem Nutzer bereits gestellt, erstelle eine "
            f"INHALTLICH ANDERE Frage (anderer Aspekt/Detail des Themas):\n{avoid_liste}"
        )
    return Task(
        description=(
            f"Nutze AUSSCHLIESSLICH das folgende Kursmaterial:\n\n{context}\n\n"
            f"Erstelle eine Multiple-Choice-Frage mit Schwierigkeitsgrad "
            f"'{difficulty}' zum Thema '{topic}'.\n" 
            "1. Formuliere darauf basierend EINE klare Frage, ausschließlich aus dem obigen Material.\n"
            "2. Erstelle genau 4 Antwortoptionen. Entscheide selbst, ob 1, 2 oder 3 davon korrekt sind "
            "- der Rest sind plausible Distraktoren. Variiere das nach Möglichkeit über verschiedene "
            "Fragen hinweg, statt immer nur eine einzige korrekte Antwort zu wählen.\n"
            "3. Gib die Indizes (0-3) ALLER korrekten Antworten als Liste an.\n"
            "4. WICHTIG - Prüfe deine Antwort, bevor du sie abgibst: Lies JEDE als korrekt markierte "
            "Option noch einmal und vergleiche sie wortwörtlich mit dem Material oben. Steht die "
            "Aussage jeder markierten Option so - oder inhaltlich gleichwertig - im Material? "
            "Widerspricht deine Begründung einer der von dir gewählten Optionen in irgendeinem Punkt? "
            "Falls ja, korrigiere die betroffene Option oder passe die Liste der korrekten Antworten an, "
            "bevor du antwortest.\n"
            "5. Begründe kurz, warum die gewählten Antworten korrekt sind und die übrigen nicht. Die "
            "Begründung darf keiner der als korrekt markierten Optionen widersprechen.\n"
            "6. Trage im Feld 'based_on' die Heading-Pfade der genutzten Chunks ein.\n"
            "7. Antworte NUR mit den Feldern des vorgegebenen Ausgabeformats."
            f"{avoid_block}"
        ),
        expected_output="Ein MultipleChoiceQuestion-Objekt mit allen Feldern korrekt befüllt.",
        agent=exercise_agent,
        output_pydantic=MultipleChoiceQuestion,
    )

def build_oq_task(topic: str, difficulty: str, previous_questions: List[str], context: str) -> Task:
    avoid_block="" 
    if previous_questions:
        avoid_liste = "\n".join(f"- {q}" for q in previous_questions)
        avoid_block = (
            "\n\nWICHTIG: Diese Fragen wurden dem Nutzer bereits gestellt, erstelle eine "
            f"INHALTLICH ANDERE Frage (anderer Aspekt/Detail des Themas):\n{avoid_liste}"
        )
    return Task(
        description=(
            f"Nutze AUSSCHLIESSLICH das folgende Kursmaterial:\n\n{context}\n\n"
            f"Erstelle eine Frage mit Schwierigkeitsgrad '{difficulty}' zum Thema '{topic}'.\n"
            "1. Formuliere darauf basierend EINE klare, OFFENE Frage, die den Studierenden auffordert, "
            "den Sachverhalt in eigenen Worten zu erklären (z.B. mit 'Wie...', 'Erkläre...', "
            "'Was passiert, wenn...', 'Warum...'). Vermeide Formulierungen wie 'Welche Aussage "
            "beschreibt...' oder 'Was trifft zu...', die zu einer Multiple-Choice-Frage passen "
            "würden, ausschließlich aus dem obigen Material.\n"
            "2. Wähle genau EINEN konkreten Teilaspekt aus dem Kursmaterial. Frage NICHT nach "
            "einem Überblick über das ganze Thema und kombiniere keine unabhängigen Konzepte.\n"
            "3. Bevorzuge eine konkrete Anwendung: ein kurzes Codebeispiel erklären, einen "
            "Fehler analysieren, zwei eng zusammengehörige Fälle vergleichen oder die Folge "
            "einer einzelnen Regel begründen. Nutze höchstens zwei eng verbundene Teilanforderungen.\n"
            "4. Formuliere genau 2 bis 4 kurze Rubrikpunkte. Jeder Rubrikpunkt prüft genau "
            "EINEN Sachverhalt, nach dem die Frage ausdrücklich fragt. Die Rubrik darf keine "
            "zusätzlichen Themen oder geheimen Erwartungen einführen.\n"
            "5. Die Musterlösung in explanation_of_answer muss jeden Rubrikpunkt ausdrücklich "
            "abdecken und darf keine zusätzlichen Bewertungsanforderungen enthalten.\n"
            "6. Prüfe vor der Ausgabe: Gehören Frage, alle Rubrikpunkte und Musterlösung "
            "wirklich zu demselben engen Teilaspekt? Falls nicht, vereinfache die Frage.\n"
            "7. Trage im Feld 'based_on' die Heading-Pfade der genutzten Chunks ein.\n"
            "8. Antworte NUR mit den Feldern des vorgegebenen Ausgabeformats."
            f"{avoid_block}"
        ),
                     expected_output="Ein Question-Objekt mit allen Feldern korrekt befüllt.",
                     agent=exercise_agent,
                     output_pydantic=OpenQuestion,
    )

def create_multiple_choice_question(
    doc_id, topic: str, difficulty: str = "mittel", previous_questions: Optional[List[str]] = None
) -> MultipleChoiceQuestion:
    results = retrieve(topic, doc_id, top_k=5)
    context = format_for_prompt(results)

    task = build_mc_task(topic, difficulty, previous_questions or [], context)
    crew = Crew(agents=[exercise_agent], tasks=[task], process=Process.sequential, verbose=True)
    mcq = crew.kickoff().pydantic

    # Override the model's own restatement with the actual input values
    mcq.topic = topic
    mcq.difficulty = difficulty
    
    return mcq

def create_open_question(
    doc_id, topic: str, difficulty: str = "mittel", previous_questions: Optional[List[str]] = None         
) -> OpenQuestion: 
    results = retrieve(topic, doc_id, top_k=5) 
    context = format_for_prompt(results)
    
    task = build_oq_task(topic, difficulty, previous_questions or [], context)
    crew = Crew(agents=[exercise_agent], tasks=[task], process=Process.sequential, verbose=True) 
    oq   = crew.kickoff().pydantic 

    oq.topic = topic 
    oq.difficulty = difficulty 

    return oq