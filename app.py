import html
import math

import requests
from flask import Flask, jsonify, request

from models import Session, User, db

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///quiz.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

TRIVIA_URL = "https://opentdb.com/api.php?amount=5&type=multiple"
TIME_LIMIT = 15


# ---------------------------------------------------------------------------
# POST /start
# ---------------------------------------------------------------------------
@app.route("/start", methods=["POST"])
def start():
    data = request.get_json()
    username = data.get("username", "").strip()
    if not username:
        return jsonify({"error": "Username is required"}), 400

    user = User.query.filter_by(username=username).first()
    if user is None:
        user = User(username=username)
        db.session.add(user)
        db.session.commit()

    try:
        resp = requests.get(TRIVIA_URL, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return jsonify({"error": f"Failed to fetch questions: {str(e)}"}), 500

    if data["response_code"] != 0 or not data["results"]:
        return jsonify({"error": "No questions returned from API"}), 500

    questions = []
    for i, q in enumerate(data["results"]):
        correct = html.unescape(q["correct_answer"])
        incorrect = [html.unescape(a) for a in q["incorrect_answers"]]
        options = [correct] + incorrect
        options.sort()
        questions.append({
            "id": i + 1,
            "question": html.unescape(q["question"]),
            "options": options,
            "correct_answer": correct,
            "time_limit": TIME_LIMIT,
        })

    session = Session(user_id=user.id, questions=questions)
    db.session.add(session)
    db.session.commit()

    first = questions[0]
    return jsonify({
        "session_id": session.id,
        "username": user.username,
        "score": user.score,
        "total_questions": len(questions),
        "question": {
            "id": first["id"],
            "question": first["question"],
            "options": first["options"],
            "time_limit": first["time_limit"],
        },
    })


# ---------------------------------------------------------------------------
# POST /answer
# ---------------------------------------------------------------------------
@app.route("/answer", methods=["POST"])
def answer():
    data = request.get_json()
    session_id = data.get("session_id")
    selected_answer = data.get("answer", "").strip()

    session = Session.query.get(session_id)
    if session is None:
        return jsonify({"error": "Invalid session_id"}), 404

    if not session.is_active:
        return jsonify({"error": "Session already finished"}), 400

    index = session.current_index
    questions = session.questions

    if index >= len(questions):
        return jsonify({"error": "No more questions"}), 400

    q = questions[index]
    is_correct = selected_answer == q["correct_answer"]

    answer_time = data.get("answer_time", q["time_limit"])
    if not isinstance(answer_time, (int, float)):
        answer_time = q["time_limit"]

    if is_correct:
        ratio = max(0, min(answer_time / q["time_limit"], 1))
        points = 100 + math.floor((1 - ratio) * 50)
    else:
        points = 0

    user = User.query.get(session.user_id)
    user.score += points

    session.current_index = index + 1
    finished = session.current_index >= len(session.questions)
    if finished:
        session.is_active = False

    db.session.commit()

    result = {
        "is_correct": is_correct,
        "correct_answer": q["correct_answer"],
        "points_awarded": points,
        "total_score": user.score,
        "finished": finished,
    }

    if not finished:
        next_q = session.questions[session.current_index]
        result["next_question"] = {
            "id": next_q["id"],
            "question": next_q["question"],
            "options": next_q["options"],
            "time_limit": next_q["time_limit"],
        }

    return jsonify(result)


# ---------------------------------------------------------------------------
# GET /leaderboard
# ---------------------------------------------------------------------------
@app.route("/leaderboard", methods=["GET"])
def leaderboard():
    users = User.query.order_by(User.score.desc()).all()
    return jsonify([
        {"id": u.id, "username": u.username, "score": u.score}
        for u in users
    ])


@app.before_request
def _create_tables():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)
