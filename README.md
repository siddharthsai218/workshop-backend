# Quiz Game — Backend

A single-game multiplayer quiz backend (Kahoot-style, simplified) built
with Flask + SQLite. Designed as a clean teaching example for a workshop.

Questions are fetched live from the [Open Trivia DB](https://opentdb.com/) API
when the admin starts the game — no need to write your own questions.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Server starts at **http://127.0.0.1:5000**.

## Endpoints

| Method | Path                | Description                                |
|--------|---------------------|--------------------------------------------|
| POST   | `/join`             | Join the game (body: `{"name": "Alice"}`)  |
| GET    | `/game/state`       | Game status, question index, player count  |
| POST   | `/admin/start`      | Fetches questions from API and starts game |
| GET    | `/question/current` | Current question (includes correct answer) |
| GET    | `/questions`        | All questions (load upfront if you prefer) |
| POST   | `/answer`           | Submit an answer, get scored               |
| POST   | `/admin/next`       | Advance to next question / finish game     |
| GET    | `/leaderboard`      | Players sorted by score                    |
| POST   | `/admin/reset`      | Wipe everything, reset to waiting          |

## Typical curl flow

```bash
# 1. Players join
curl -X POST http://127.0.0.1:5000/join -H "Content-Type: application/json" -d '{"name": "Alice"}'
curl -X POST http://127.0.0.1:5000/join -H "Content-Type: application/json" -d '{"name": "Bob"}'

# 2. Admin starts (fetches 5 random questions from Open Trivia DB)
curl -X POST http://127.0.0.1:5000/admin/start

# 3. Get current question
curl http://127.0.0.1:5000/question/current

# 4. Submit answers
curl -X POST http://127.0.0.1:5000/answer \
  -H "Content-Type: application/json" \
  -d '{"player_id": 1, "question_id": 1, "selected_answer": "Paris", "answer_time": 3.0}'

# 5. Admin advances
curl -X POST http://127.0.0.1:5000/admin/next

# 6. Leaderboard
curl http://127.0.0.1:5000/leaderboard

# 7. Reset
curl -X POST http://127.0.0.1:5000/admin/reset
```
