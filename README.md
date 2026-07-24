# Quiz Game — Backend

A single-game multiplayer quiz backend (Kahoot-style, simplified) built
with Flask + SQLite. Designed as a clean teaching example.

## How it works

- One game at a time — every visitor joins the same active game.
- Players enter a name → join the lobby → admin starts the game →
  questions appear one-by-one → players answer → leaderboard at the end.
- The frontend polls the server (no websockets).
- The admin advances questions manually (no auto-timer).

## Setup

```bash
# 1. Create a virtual environment (optional but recommended)
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the server
python app.py
```

The server starts at **http://127.0.0.1:5000**.

## Endpoints

| Method | Path                | Description                                |
|--------|---------------------|--------------------------------------------|
| POST   | `/join`             | Join the game (body: `{"name": "Alice"}`)  |
| GET    | `/game/state`       | Game status, question index, player count  |
| POST   | `/admin/start`      | Start the game (must have questions loaded)|
| GET    | `/question/current` | Current question (no correct answer)        |
| POST   | `/answer`           | Submit an answer                           |
| POST   | `/admin/next`       | Advance to next question / finish game     |
| GET    | `/leaderboard`      | Players sorted by score                    |
| POST   | `/admin/reset`      | Wipe all players/answers, reset to waiting |

## Typical flow

```bash
# 1. Admin starts the server
python app.py

# 2. Players join
curl -X POST http://127.0.0.1:5000/join -H "Content-Type: application/json" -d '{"name": "Alice"}'
curl -X POST http://127.0.0.1:5000/join -H "Content-Type: application/json" -d '{"name": "Bob"}'

# 3. Admin starts the game
curl -X POST http://127.0.0.1:5000/admin/start

# 4. Players get the current question
curl http://127.0.0.1:5000/question/current

# 5. Players submit answers
curl -X POST http://127.0.0.1:5000/answer \
  -H "Content-Type: application/json" \
  -d '{"player_id": 1, "question_id": 1, "selected_answer": "Paris", "answer_time": 5.2}'

# 6. Admin advances
curl -X POST http://127.0.0.1:5000/admin/next

# 7. After the last question, view the leaderboard
curl http://127.0.0.1:5000/leaderboard

# 8. Reset for another round
curl -X POST http://127.0.0.1:5000/admin/reset
```
