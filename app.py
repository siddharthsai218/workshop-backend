import html
import math
import os

import requests
from flask import Flask, jsonify, request

from models import Answer, GameState, Player, Question, db

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///quiz.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

TRIVIA_API_URL = "https://opentdb.com/api.php?amount=5&type=multiple"
DEFAULT_TIME_LIMIT = 15


def get_game_state():
    state = GameState.query.first()
    if state is None:
        state = GameState(status="waiting", current_question_index=0)
        db.session.add(state)
        db.session.commit()
    return state


def fetch_questions():
    resp = requests.get(TRIVIA_API_URL)
    resp.raise_for_status()
    data = resp.json()

    if data["response_code"] != 0:
        raise RuntimeError(f"Trivia API error: response_code={data['response_code']}")

    Question.query.delete()

    for i, q in enumerate(data["results"]):
        correct = html.unescape(q["correct_answer"])
        incorrect = [html.unescape(a) for a in q["incorrect_answers"]]

        options = [correct] + incorrect
        options.sort()

        question = Question(
            id=i + 1,
            question_text=html.unescape(q["question"]),
            options=options,
            correct_answer=correct,
            time_limit=DEFAULT_TIME_LIMIT,
        )
        db.session.add(question)

    db.session.commit()


# ---------------------------------------------------------------------------
# 1. POST /join — a player joins the lobby
# ---------------------------------------------------------------------------
@app.route("/join", methods=["POST"])
def join():
    data = request.get_json()
    name = data.get("name", "").strip()

    if not name:
        return jsonify({"error": "Name is required"}), 400

    state = get_game_state()
    if state.status != "waiting":
        return jsonify({"error": "Game already started"}), 400

    if Player.query.filter_by(name=name).first() is not None:
        return jsonify({"error": "Name already taken"}), 400

    player = Player(name=name)
    db.session.add(player)
    db.session.commit()

    return jsonify({"id": player.id, "name": player.name}), 201


# ---------------------------------------------------------------------------
# 2. GET /game/state — returns current game state
# ---------------------------------------------------------------------------
@app.route("/game/state", methods=["GET"])
def game_state():
    state = get_game_state()
    return jsonify(state.to_dict())


# ---------------------------------------------------------------------------
# 3. POST /admin/start — fetches questions from Open Trivia DB and starts
# ---------------------------------------------------------------------------
@app.route("/admin/start", methods=["POST"])
def admin_start():
    try:
        fetch_questions()
    except Exception as e:
        return jsonify({"error": f"Failed to fetch questions: {str(e)}"}), 500

    total = Question.query.count()
    if total == 0:
        return jsonify({"error": "No questions fetched"}), 500

    state = get_game_state()
    state.status = "in_progress"
    state.current_question_index = 0
    db.session.commit()

    return jsonify({"message": "Game started", "total_questions": total})


# ---------------------------------------------------------------------------
# 4. GET /question/current — returns the current question
# ---------------------------------------------------------------------------
@app.route("/question/current", methods=["GET"])
def current_question():
    state = get_game_state()
    total = Question.query.count()

    if state.status != "in_progress":
        return jsonify({"error": "Game is not in progress"}), 400

    if total == 0 or state.current_question_index >= total:
        return jsonify({"error": "No more questions"}), 400

    q = Question.query.filter_by(id=state.current_question_index + 1).first()
    if q is None:
        return jsonify({"error": "Question not found"}), 404

    return jsonify({
        "id": q.id,
        "question": q.question_text,
        "options": q.options,
        "correct_answer": q.correct_answer,
        "time_limit": q.time_limit,
    })


# ---------------------------------------------------------------------------
# 5. GET /questions — returns all questions
# ---------------------------------------------------------------------------
@app.route("/questions", methods=["GET"])
def all_questions():
    questions = Question.query.order_by(Question.id).all()
    return jsonify([
        {
            "id": q.id,
            "question": q.question_text,
            "options": q.options,
            "correct_answer": q.correct_answer,
            "time_limit": q.time_limit,
        }
        for q in questions
    ])


# ---------------------------------------------------------------------------
# 6. POST /answer — submit an answer
# ---------------------------------------------------------------------------
@app.route("/answer", methods=["POST"])
def submit_answer():
    data = request.get_json()
    player_id = data.get("player_id")
    question_id = data.get("question_id")
    selected_answer = data.get("selected_answer", "").strip()
    answer_time = data.get("answer_time")

    player = Player.query.get(player_id)
    if player is None:
        return jsonify({"error": "Player not found"}), 404

    if answer_time is None or not isinstance(answer_time, (int, float)):
        return jsonify({"error": "answer_time must be a number (seconds)"}), 400

    existing = Answer.query.filter_by(
        player_id=player_id, question_id=question_id
    ).first()
    if existing is not None:
        return jsonify({"error": "Already answered this question"}), 400

    question = Question.query.get(question_id)
    if question is None:
        return jsonify({"error": "Invalid question_id"}), 400

    is_correct = selected_answer == question.correct_answer

    if is_correct:
        base_points = 100
        ratio = max(0, min(answer_time / question.time_limit, 1))
        speed_bonus = math.floor((1 - ratio) * 50)
        points_awarded = base_points + speed_bonus
    else:
        points_awarded = 0

    answer = Answer(
        player_id=player_id,
        question_id=question_id,
        selected_answer=selected_answer,
        is_correct=is_correct,
        answer_time=answer_time,
        points_awarded=points_awarded,
    )
    db.session.add(answer)

    player.score += points_awarded
    db.session.commit()

    return jsonify({
        "is_correct": is_correct,
        "correct_answer": question.correct_answer,
        "points_awarded": points_awarded,
    })


# ---------------------------------------------------------------------------
# 7. POST /admin/next — advance to next question
# ---------------------------------------------------------------------------
@app.route("/admin/next", methods=["POST"])
def admin_next():
    state = get_game_state()
    total = Question.query.count()

    if state.status != "in_progress":
        return jsonify({"error": "Game is not in progress"}), 400

    next_index = state.current_question_index + 1

    if next_index >= total:
        state.status = "finished"
        state.current_question_index = 0
        db.session.commit()
        return jsonify({"message": "Game finished! Check /leaderboard"})

    state.current_question_index = next_index
    db.session.commit()

    return jsonify({
        "message": "Advanced to next question",
        "current_question_index": next_index,
    })


# ---------------------------------------------------------------------------
# 8. GET /leaderboard — players sorted by score
# ---------------------------------------------------------------------------
@app.route("/leaderboard", methods=["GET"])
def leaderboard():
    players = Player.query.order_by(Player.score.desc()).all()
    return jsonify([p.to_dict() for p in players])


# ---------------------------------------------------------------------------
# 9. POST /admin/reset — wipe everything and restart
# ---------------------------------------------------------------------------
@app.route("/admin/reset", methods=["POST"])
def admin_reset():
    Answer.query.delete()
    Player.query.delete()
    Question.query.delete()
    state = get_game_state()
    state.status = "waiting"
    state.current_question_index = 0
    db.session.commit()
    return jsonify({"message": "Game reset. Players can join again."})


@app.before_request
def _create_tables():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)
