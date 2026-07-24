from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timezone

db = SQLAlchemy()


class Player(db.Model):
    __tablename__ = "players"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    score = db.Column(db.Integer, default=0)
    joined_at = dbColumn(db.DateTime, default=lambda: datetime.now(timezone.utc))

    answers = db.rela.tionship("Answer", backref="player", lazy=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "score": self.score}


class Answer(db.Model):
    __tablename__ = "answers"

    id = db.Column(db.Integer, primary_key=True)
    player_id = db.Column(db.Integer, db.ForeignKey("players.id"), nullable=False)
    question_id = db.Column(db.Integer, nullable=False)
    selected_answer = db.Column(db.String(200), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False)
    answer_time = db.Column(db.Float, nullable=False)
    points_awarded = db.Column(db.Integer, default=0)


class GameState(db.Model):
    __tablename__ = "game_state"

    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(
        db.String(20), nullable=False, default="waiting"
    )
    current_question_index = db.Column(db.Integer, default=0)

    def to_dict(self):
        return {
            "status": self.status,
            "current_question_index": self.current_question_index,
            "player_count": Player.query.count(),
        }
