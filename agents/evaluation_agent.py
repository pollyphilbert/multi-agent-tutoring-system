import ollama
import re
from crewai import Agent
from pipeline.retrieval_tool import retrieve, format_for_prompt
import json

def _strip_chunk_citations(text: str) -> str:
    """
    Removes internal chunk-citation markers (e.g. "[1]", "(siehe [2])",
    "(siehe [1] und [3])") that the model may echo into its reasoning text.
    """
    if not text:
        return text
 
    # Remove "(siehe [1])", "(siehe [1] und [2])", "(siehe [1], [2])" etc.
    text = re.sub(
        r"\(?\s*siehe\s*\[\d+\](?:\s*(?:,|und)\s*\[\d+\])*\s*\)?",
        "",
        text,
        flags=re.IGNORECASE,
    )
    
    # Remove any remaining standalone bracket citations like [1], [2]
    text = re.sub(r"\[\d+\]", "", text)
    # Clean up now-empty parentheses left behind (e.g. "([1])" -> "()")
    text = re.sub(r"\(\s*\)", "", text)
    # Clean up leftover double spaces and stray space-before-punctuation
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"\s{2,}", " ", text).strip()
 
    return text

class EvaluationAgent:
    def __init__(self, model: str = "gemma3:12b"):
        self.model = model
        self.agent = Agent(
            role="Tutor Bewertungsassistent",
            goal="Bewerte die Antwort des Studierenden auf eine Multiple-Choice- oder offene Frage fair und präzise",
            backstory="""Du bist ein erfahrener Tutor an einer deutschen Universität. 
            Du bewertest Antworten von Studierenden sachlich und strukturiert 
            basierend auf dem bereitgestellten Kursmaterial.""",
            verbose=True,
            allow_delegation=False
        )

    def evaluate_multiple_choice(
        self,
        question: str,
        options: dict,
        correct_options: list,
        student_answers: list,
        context: str
    ) -> dict:
        """
        Evaluates a multiple choice answer (single or multiple correct options).

        Args:
            question: The exercise question
            options: dict like {"A": "...", "B": "...", "C": "...", "D": "..."}
            correct_options: list of correct letters e.g. ["B"] or ["A", "D"]
            student_answers: list of chosen letters e.g. ["A"] or ["A", "B"]
            context: formatted chunks from format_for_prompt()

        Returns:
            dict with keys: verdict, student_answers, correct_answers,
                           missed, wrong, reason
        """

        correct_set = set(o.upper() for o in correct_options)
        student_set = set(a.upper() for a in student_answers)

        if student_set == correct_set:
            verdict = "correct"
        elif student_set & correct_set:
            verdict = "partial"
        else:
            verdict = "incorrect"

        missed = sorted(correct_set - student_set)
        wrong = sorted(student_set - correct_set)

        options_text = "\n".join([f"{k}) {v}" for k, v in options.items()])
        correct_text = ", ".join(sorted(correct_set))
        student_text = ", ".join(sorted(student_set)) if student_set else "keine Antwort"
        missed_text = f"Nicht gewählte richtige Antworten: {', '.join(missed)}" if missed else ""
        wrong_text = f"Falsch gewählte Antworten: {', '.join(wrong)}" if wrong else ""

        verdict_german = {
            "correct": "Richtig",
            "partial": "Teilweise richtig",
            "incorrect": "Falsch"
        }[verdict]

        prompt = f"""Du bist ein Tutor. Ein Studierender hat eine Multiple-Choice-Frage beantwortet.

Frage: {question}

Antwortmöglichkeiten:
{options_text}

Richtige Antwort(en): {correct_text}
Antwort des Studierenden: {student_text}
Bewertung: {verdict_german}
{missed_text}
{wrong_text}

Relevanter Inhalt aus dem Skript:
{context}

WICHTIG: Bevor du antwortest, prüfe deine Begründung gegen den obigen Skriptinhalt. 
Stimmt deine Erklärung wortwörtlich mit dem Material überein? Widerspricht sich 
deine Begründung nicht selbst (z.B. beschreibst du das Verhalten einer anderen 
Option als der, die du begründest)? Falls du dir unsicher bist, halte dich so nah 
wie möglich an die exakte Formulierung im Material.

WICHTIG: Der obige Skriptinhalt ist in nummerierte Abschnitte wie [1], [2] usw. 
unterteilt - das ist NUR eine interne Kennzeichnung für dich. Der Studierende 
sieht diese Nummerierung nicht und weiß nicht, was sie bedeutet. Verwende diese 
Nummern NIEMALS in deiner Antwort (z.B. nicht "siehe [1]" oder "(vgl. [2])"). 
Formuliere deine Begründung als eigenständigen, in sich verständlichen Text.
 

Fasse in 1-2 Sätzen auf Deutsch zusammen warum welche Antworten richtig oder falsch sind.
Antworte nur mit der Begründung, ohne Einleitung oder Wiederholung der Frage."""

        response = ollama.chat(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )

        reason = _strip_chunk_citations(response["message"]["content"].strip())

        return {
            "verdict": verdict,
            "student_answers": sorted(student_set),
            "correct_answers": sorted(correct_set),
            "missed": missed,
            "wrong": wrong,
            "reason": reason
        }
    
    def evaluate_open_question(
            self,
            question: str,
            rubric_points: str,
            student_answer: str,
            context: str
    ) -> dict:
        """
        Evaluates an open-ended answer against a rubric of key points.

        Args:
            question: The exercise question
            rubric_points: list of specific facts the answer should cover,
                            e.g. ["mentions X", "explains Y"]
            student_answer: the student's free-text answer
            context: formatted chunks from format_for_prompt()

        Returns:
            dict with keys: verdict, points_covered, points_missed,
                        coverage_ratio, reason
        """

        points_text = "\n".join([f"{i+1}. {p}" for i, p in enumerate(rubric_points)])

        prompt = f"""Du bist ein Tutor. Ein Studierender hat eine offene Frage beantwortet.

Frage: {question}

Antwort des Studierenden:
{student_answer}

Die Antwort sollte folgende Punkte abdecken:
{points_text}

Relevanter Inhalt aus dem Skript:
{context}

WICHTIG: Prüfe für JEDEN Punkt einzeln und unabhängig, ob er in der Antwort des 
Studierenden sinngemäß enthalten ist. Die Formulierung darf abweichen, solange 
der inhaltliche Punkt korrekt wiedergegeben wird. Ein Punkt gilt nur als 
abgedeckt, wenn er tatsächlich in der Antwort vorkommt - nicht, weil er 
thematisch verwandt klingt oder weil du selbst weißt, dass er zum Thema gehört.

KRITISCH: Wenn die Antwort vage, sehr kurz, oder inhaltsleer ist (z.B. nur eine 
allgemeine Aussage ohne konkrete Fakten), markiere ALLE Punkte als nicht abgedeckt, 
auch wenn das Thema grundsätzlich passt. Erfinde oder ergänze keine Inhalte, die 
der Studierende nicht explizit geschrieben hat - auch nicht "implizit".

KRITISCH: Jedes Zitat darf nur EINEN Punkt belegen. Verwende niemals dasselbe 
Zitat oder einen Ausschnitt/Teilstück eines bereits verwendeten Zitats als Beleg 
für mehrere unterschiedliche Punkte.

KRITISCH: Wenn die Antwort des Studierenden das gesamte Thema pauschal verneint 
oder ablehnt (z.B. "Es gibt keinen Unterschied", "Das trifft nicht zu"), ohne 
eine inhaltliche Begründung zu liefern, markiere ALLE Punkte als nicht abgedeckt. 
Eine pauschale Verneinung ohne Inhalt kann niemals als Beleg für einen 
spezifischen inhaltlichen Punkt dienen, selbst wenn einzelne Wörter daraus 
zufällig zum Thema passen.

WICHTIG: Der obige Skriptinhalt ist in nummerierte Abschnitte wie [1], [2] usw. 
unterteilt - das ist NUR eine interne Kennzeichnung für dich. Verwende diese 
Nummern NIEMALS im Feld "begruendung" (z.B. nicht "siehe [1]"). Der Studierende 
sieht diese Nummerierung nicht.

Antworte AUSSCHLIESSLICH im folgenden JSON-Format, ohne zusätzlichen Text:
{{
  "point_results": [
    {{"point": "<Text des Punkts>", "covered": true oder false, "zitat": "<wortwörtliches Zitat aus der Antwort des Studierenden, 
    das diesen Punkt belegt, oder null falls nicht abgedeckt>", "begruendung": "<1 Satz>"}}
  ]
}}

KRITISCH: Das Feld "zitat" muss ein wortwörtliches, zusammenhängendes Zitat direkt 
aus der Antwort des Studierenden sein - kopiere den Text exakt. Wenn du kein echtes 
Zitat aus der Antwort findest, das diesen Punkt belegt, setze "covered" auf false 
und "zitat" auf null. Du darfst KEIN Zitat erfinden oder paraphrasieren.
"""
        response = ollama.chat(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )

        raw = response["message"]["content"].strip()
        
        # Strip markdown code fences if the model wraps the JSON in them
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        try:
            parsed = json.loads(raw)
            point_results = parsed["point_results"]
        except (json.JSONDecodeError, KeyError, IndexError):
            # Fallback: if parsing fails, treat as ungraded rather than crashing
            return {
                "verdict": "ungraded",
                "points_covered": [],
                "points_missed": rubric_points,
                "coverage_ratio": 0.0,
                "reason": "Automatische Bewertung fehlgeschlagen. Bitte manuell prüfen."
            }
        
        covered = []
        missed = []
        accepted_quotes = []
        for r in point_results:
            quote = r.get("zitat")
            normalized_quote = quote.strip().lower() if quote else None
            
            is_valid = False
            if r.get("covered") and normalized_quote and normalized_quote in student_answer.lower():
                # Reject quotes too short/generic to actually carry specific meaning
                long_enough = len(normalized_quote.split()) >= 4

                # Reject if this quote overlaps with (is contained in, or contains)
                # a quote already used for another point 
                overlaps_existing = any(
                    normalized_quote in used or used in normalized_quote
                    for used in accepted_quotes
                )

                is_valid = long_enough and not overlaps_existing

            if is_valid:
                covered.append(r["point"])
                accepted_quotes.append(normalized_quote)
            else:
                missed.append(r["point"])
        
        coverage_ratio = len(covered) / len(rubric_points) if rubric_points else 0.0
       
        if coverage_ratio == 1.0:
            verdict = "correct"
        elif coverage_ratio > 0.0:
            verdict = "partial"
        else:
            verdict = "incorrect"

        covered_set = set(covered)
        reason_parts = []
        for r in point_results:
            point = r["point"]
            if point in covered_set:
                reason_parts.append(f"{point}: ✓ (belegt durch: \"{r.get('zitat')}\")")
            else:
                reason_parts.append(f"{point}: ✗ nicht in der Antwort enthalten")
        reason = _strip_chunk_citations("\n".join(reason_parts))

        return {
            "verdict": verdict,
            "points_covered": covered,
            "points_missed": missed,
            "coverage_ratio": round(coverage_ratio, 2),
            "reason": reason
        }