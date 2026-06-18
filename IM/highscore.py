import json
import os

class HighScoreManager:
    def __init__(self, filename="highscores.json"):
        self.filename = filename
        self.scores = []
        self.load()

    def load(self):
        if os.path.exists(self.filename):
            try:
                with open(self.filename, "r", encoding="utf-8") as f:
                    self.scores = json.load(f)
            except (json.JSONDecodeError, IOError):
                self.scores = []
        self.scores.sort(key=lambda e: e["score"], reverse=True)
        self.scores = self.scores[:10]

    def save(self):
        with open(self.filename, "w", encoding="utf-8") as f:
            json.dump(self.scores, f, indent=2, ensure_ascii=False)

    def is_high_score(self, score):
        return len(self.scores) < 10 or score > self.scores[-1]["score"]

    def add_score(self, name, score):
        if not self.is_high_score(score) and len(self.scores) >= 10:
            return
        self.scores.append({"name": name, "score": score})
        self.scores.sort(key=lambda e: e["score"], reverse=True)
        self.scores = self.scores[:10]
        self.save()