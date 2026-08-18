from datetime import datetime

class SessionState:
    def __init__(self):
        self.current_topic = None
        self.covered_topics = []
        self.exercise_count = 0
        self.hint_count = 0
        self.max_hints = 3
        self.current_student_input = None 
        self.current_exercise_question = None
        self.current_exercise_options = None
        self.current_exercise_correct = None
        self.current_exercise_rubric = None
        self.current_exercise_explanation = None
        self.score = {}
        self.session_start = datetime.now().isoformat()
        self.asked_questions = {}

    def set_mcq_exercise(self, mcq, options: dict, correct_options: list):
        """Loads a freshly generated exercise into session state."""
        self.current_topic = mcq.topic
        self.current_exercise_question = mcq.question_text
        self.current_exercise_options = options
        self.current_exercise_correct = correct_options
        self.current_exercise_explanation = mcq.explanation_of_answer
        self.hint_count = 0
        self.exercise_count += 1
        if mcq.topic not in self.covered_topics:
            self.covered_topics.append(mcq.topic)
        self.asked_questions.setdefault(mcq.topic, []).append(mcq.question_text)

    def set_open_exercise(self, oq):
        """Loads a freshly generated open-ended exercise into session state."""
        self.current_topic = oq.topic
        self.current_exercise_question = oq.question_text
        self.current_exercise_options = None
        self.current_exercise_correct = None
        self.current_exercise_rubric = oq.rubric_points
        self.current_exercise_explanation = oq.explanation_of_answer
        self.hint_count = 0
        self.exercise_count += 1
        if oq.topic not in self.covered_topics:
            self.covered_topics.append(oq.topic)
        self.asked_questions.setdefault(oq.topic, []).append(oq.question_text)   

    def get_recent_questions(self, topic: str, limit: int = 10) -> list:
        return self.asked_questions.get(topic, [])[-limit:]

    def add_result(self, topic: str, verdict: str, hints_used: int = 0, points: float = None):
        if topic not in self.score:
            self.score[topic] = []

        if points is None:
            points = {
                "correct": 1.0,
                "partial": 0.5,
                "incorrect": 0.0
            }.get(verdict, 0.0)

        self.score[topic].append({
            "verdict": verdict,
            "points": points,
            "hints_used": hints_used,
            "timestamp": datetime.now().isoformat()
        })
    
    def get_topic_score(self, topic: str) -> float:

        if topic not in self.score or not self.score[topic]:
            return 0.0
        
        results = self.score[topic]
        total_points = sum(r["points"] for r in results)
        return total_points / len(results)
    
    def get_weak_topics(self, threshold: float = 0.5) -> list:
        return [
            topic for topic in self.score
            if self.get_topic_score(topic) <= threshold
        ]
    
    def get_summary(self) -> dict:
        return {
            "session_start": self.session_start,
            "covered_topics": self.covered_topics,
            "exercise_count": self.exercise_count,
            "scores": {
                topic: round(self.get_topic_score(topic), 2)
                for topic in self.score
            },
            "weak_topics": self.get_weak_topics()
        }
    
    def reset_exercise_state(self):
        self.exercise_count = 0
        self.hint_count = 0
        self.current_exercise_question = None
        self.current_exercise_options = None
        self.current_exercise_correct = None
        self.current_exercise_rubric = None
        self.current_exercise_explanation = None


