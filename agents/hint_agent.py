import ollama
from crewai import Agent

class HintAgent:
    def __init__(self, model: str = "gemma3:12b"):
        self.model = model
        self.agent = Agent(
            role="Tutor Hinweisgeber",
            goal="Gib dem Studierenden hilfreiche Hinweise ohne die Antwort direkt zu verraten",
            backstory="""Du bist ein geduldiger Tutor an einer deutschen Universität.
            Du gibst Studierenden schrittweise Hinweise, die ihnen helfen sollen die Antwort 
            selbst zu finden, ohne die Lösung direkt zu verraten.""",
            verbose=True,
            allow_delegation=False
        )

    def give_hint_mcq(
            self,
            question: str,
            options: dict,
            correct_options: list,
            missed: list,
            wrong: list,
            hint_number: int,
            context: str,
    ) -> str:
        """
        Generates a progressive hint based on hint number for a multiple choise question.

        Args:
            question: The exercise question
            options: dict like {"A": "...", "B": "...", "C": "...", "D": "..."}
            correct_options: list of correct letters e.g. ["B"]
            missed: correct options the student didn't pick e.g. ["D"]
            wrong: options the student picked incorrectly e.g. ["C"]
            hint_number: 1, 2, or 3
            context: formatted chunks from format_for_prompt()

        Returns:
            hint string in German
        """

        options_text = "\n".join([f"{k}) {v}" for k, v in options.items()])
        
        missed_text = ""
        if missed:
            missed_options = "\n".join([f"{k}) {options[k]}" for k in missed if k in options])
            missed_text = f"Nicht gewählte richtige Antworten:\n{missed_options}"
        
        wrong_text = ""
        if wrong:
            wrong_options = "\n".join([f"{k}) {options[k]}" for k in wrong if k in options])
            wrong_text = f"Falsch gewählte Antworten:\n{wrong_options}"

        hint_instructions = {
            1: """Gib einen sehr allgemeinen Hinweis der in die richtige Richtung zeigt.
Beziehe dich auf das grundlegende Konzept ohne spezifische Details zu nennen.
Erwähne NICHT welche Option richtig ist.""",

            2: """Gib einen spezifischeren Hinweis der auf das relevante Konzept eingeht.
Falls der Studierende falsche Optionen gewählt hat, erkläre kurz warum diese nicht passen.
Erwähne NICHT welche Option richtig ist.""",

            3: """Gib einen sehr direkten Hinweis der fast die Antwort verrät.
Beschreibe die richtige Antwort so genau wie möglich ohne den Buchstaben zu nennen.
Falls falsche Optionen gewählt wurden, erkläre klar warum diese falsch sind."""
        }[hint_number]

        prompt = f"""Du bist ein Tutor und gibst Hinweis {hint_number} von 3.

Frage: {question}

Antwortmöglichkeiten:
{options_text}

{missed_text}
{wrong_text}

Relevanter Inhalt aus dem Skript:
{context}

Anweisung: {hint_instructions}

WICHTIG: Prüfe deinen Hinweis gegen den obigen Skriptinhalt, bevor du antwortest. 
Beschreibt dein Hinweis das tatsächliche Verhalten korrekt, wie es im Material steht? 
Ein falscher Hinweis ist schädlicher als gar kein Hinweis.

Antworte nur mit dem Hinweis auf Deutsch, ohne Einleitung."""

        response = ollama.chat(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )

        return response["message"]["content"].strip()
    
    def give_hint_open_question(
            self,
            question: str,
            points_missed: list,
            hint_number: int,
            context: str,
    ) -> str:
        """
        Generates a progressive hint for an open-ended question, addressing
        all currently missing rubric points together (not one at a time),
        since the hint budget (3) may be smaller than the number of gaps.
 
        Args:
            question: The exercise question
            points_missed: list of rubric points not yet covered (from evaluate_open_question)
            hint_number: 1, 2, or 3
            context: formatted chunks from format_for_prompt()
 
        Returns:
            hint string in German
        """

        if not points_missed:
            return "Deine Antwort deckt bereits alle wichtigen Punkte ab."
        
        missing_count = len(points_missed)

        hint_instructions = {
            1: f"""Der Studierende hat noch {missing_count} wichtige Aspekt(e) nicht 
angesprochen. Gib einen sehr allgemeinen Hinweis, der andeutet, dass noch mehrere 
Aspekte des Themas fehlen, ohne diese selbst zu nennen oder zu paraphrasieren.""",
 
            2: """Gib einen spezifischeren Hinweis, der auf die Art der noch fehlenden 
Aspekte eingeht (z.B. ob es um Syntax, Anwendungsfall, oder Terminologie geht). 
Formuliere die fehlenden Punkte selbst nicht direkt aus.""",
 
            3: """Gib für jeden noch fehlenden Aspekt einen kurzen, direkten Hinweis, 
der stark umschreibt, was noch fehlt - aber ohne die Punkte wortwörtlich oder 
nahezu wortwörtlich vorwegzunehmen. Der Studierende soll die Antwort selbst 
formulieren."""
        }[hint_number]

        points_list = "\n".join(f"- {p}" for p in points_missed)

        prompt = f"""Du bist ein Tutor und gibst Hinweis {hint_number} von 3 zu einer offenen Frage.
 
Frage: {question}
 
Der Studierende hat bereits geantwortet, aber folgende Aspekte fehlen noch in der Antwort:
{points_list}
 
Relevanter Inhalt aus dem Skript:
{context}
 
Anweisung: {hint_instructions}
 
WICHTIG: Verrate NIEMALS einen der fehlenden Punkte wortwörtlich oder nahezu 
wortwörtlich, selbst bei Hinweis 3. Der Studierende soll die Antwort noch selbst 
formulieren müssen.
 
Antworte nur mit dem Hinweis auf Deutsch, ohne Einleitung."""
        
        response = ollama.chat(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )

        return response["message"]["content"].strip()
