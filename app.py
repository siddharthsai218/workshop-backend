import json
import math
import os

from flask import Flask, jsonify, request

from models import Answer, GameState, Player, db

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///quiz.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

QUESTIONS_FILE = os.path.join(os.path.dirname(__file__), "questions.json")


def load_questions():
    with open(QUESTIONS_FILE, "r") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Helper — ensure exactly one GameState row exists
# ---------------------------------------------------------------------------
def get_game_state():
    state = GameState.query.first()
    if state is None:
        state = GameState(status="waiting", current_question_index=0)
        db.session.add(state)
        db.session.commit()
    return state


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
# 3. POST /admin/start — admin starts the game
# ---------------------------------------------------------------------------
@app.route("/admin/start", methods=["POST"])
def admin_start():
    state = get_game_state()
    questions = load_questions()

    if not questions:
        return jsonify({"error": "No questions loaded"}), 400

    state.status = "in_progress"
    state.current_question_index = 0
    db.session.commit()

    return jsonify({"message": "Game started", "total_questions": len(questions)})


# ---------------------------------------------------------------------------
# 4. GET /question/current — returns the current question (no answer)
# ---------------------------------------------------------------------------
@app.route("/question/current", methods=["GET"])
def current_question():
    state = get_game_state()
    questions = load_questions()

    if state.status != "in_progress":
        return jsonify({"error": "Game is not in progress"}), 400

    if state.current_question_index >= len(questions):
        return jsonify({"error": "No more questions"}), 400

    q = questions[state.current_question_index]
    return jsonify({
        "id": q["id"],
        "question": q["question"],
        "options": q["options"],
        "time_limit": q["time_limit"],
    })


# ---------------------------------------------------------------------------
# 5. POST /answer — submit an answer for the current question
# ---------------------------------------------------------------------------
@app.route("/answer", methods=["POST"])
def submit_answer():
    data = request.get_json()
    player_id = data.get("player_id")
    question_id = data.get("question_id")
    selected_answer = data.get("selected_answer", "").strip()
    answer_time = data.get("answer_time")

    # --- validate player exists ---
    player = Player.query.get(player_id)
    if player is None:
        return jsonify({"error": "Player not found"}), 404

    # --- validate answer_time ---
    if answer_time is None or not isinstance(answer_time, (int, float)):
        return jsonify({"error": "answer_time must be a number (seconds)"}), 400

    # --- prevent double answering ---
    existing = Answer.query.filter_by(
        player_id=player_id, question_id=question_id
    ).first()
    if existing is not None:
        return jsonify({"error": "Already answered this question"}), 400

    # --- check correctness ---
    questions = load_questions()
    question = next((q for q in questions if q["id"] == question_id), None)
    if question is None:
        return jsonify({"error": "Invalid question_id"}), 400

    is_correct = selected_answer == question["correct_answer"]

    # --- calculate points ---
    time_limit = question["time_limit"]
    if is_correct:
        base_points = 100
        ratio = max(0, min(answer_time / time_limit, 1))
        speed_bonus = math.floor((1 - ratio) * 50)
        points_awarded = base_points + speed_bonus
    else:
        points_awarded = 0

    # --- save answer ---
    answer = Answer(
        player_id=player_id,
        question_id=question_id,
        selected_answer=selected_answer,
        is_correct=is_correct,
        answer_time=answer_time,
        points_awarded=points_awarded,
    )
    db.session.add(answer)

    # --- update player score ---
    player.score += points_awarded
    db.session.commit()

    return jsonify({
        "is_correct": is_correct,
        "correct_answer": question["correct_answer"],
        "points_awarded": points_awarded,
    })


# ---------------------------------------------------------------------------
# 6. POST /admin/next — advance to the next question
# ---------------------------------------------------------------------------
@app.route("/admin/next", methods=["POST"])
def admin_next():
    state = get_game_state()
    questions = load_questions()

    if state.status != "in_progress":
        return jsonify({"error": "Game is not in progress"}), 400

    next_index = state.current_question_index + 1

    if next_index >= len(questions):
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
# 7. GET /leaderboard — players sorted by score descending
# ---------------------------------------------------------------------------
@app.route("/leaderboard", methods=["GET"])
def leaderboard():
    players = Player.query.order_by(Player.score.desc()).all()
    return jsonify([p.to_dict() for p in players])


# ---------------------------------------------------------------------------
# 8. POST /admin/reset — wipe everything and restart
# ---------------------------------------------------------------------------
@app.route("/admin/reset", methods=["POST"])
def admin_reset():
    Answer.query.delete()
    Player.query.delete()
    state = get_game_state()
    state.status = "waiting"
    state.current_question_index = 0
    db.session.commit()
    return jsonify({"message": "Game reset. Players can join again."})


# ---------------------------------------------------------------------------
# Create tables on first request (avoids needing a separate init step)
# ---------------------------------------------------------------------------
@app.before_request
def _create_tables():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)
