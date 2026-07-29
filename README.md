# Quiz Game — Backend

3 endpoints, 1 DB table (`users`). Sessions live in memory.

## Setup

```bash
pip install -r requirements.txt
python app.py
```

## Endpoints

| Method | Path            | Description                     |
|--------|-----------------|---------------------------------|
| POST   | `/start`        | Create/get user, start a session|
| POST   | `/answer`       | Submit answer, get next or done |
| GET    | `/leaderboard`  | All users sorted by score       |

## Flow

```bash
curl -X POST http://127.0.0.1:5000/start -H "Content-Type: application/json" -d '{"username":"Alice"}'

curl -X POST http://127.0.0.1:5000/answer -H "Content-Type: application/json" \
  -d '{"session_id":"<id>","answer":"Paris","answer_time":3.0}'

curl http://127.0.0.1:5000/leaderboard
```
