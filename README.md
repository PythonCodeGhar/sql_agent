# SQL Voice Agent

Ask questions about any SQLite database by **text or voice**, from a CLI or a REST API.

## Features
- Upload your own `.db` file (CLI path prompt / `POST /databases`)
- Text or voice input
- Guardrail levels: `off`, `basic` (mask email/phone), `strict` (basic + read-only DB + SELECT only + row limit + injection check)
- Docker image + GitHub Actions publishing to GitHub Container Registry

## Run locally (CLI)
```bash
pip install -r requirements.txt
cp .env.example .env        # add GROQ_API_KEY, then: export $(cat .env | xargs)
python cli.py               # interactive menu
python cli.py --db college.db --mode voice --guardrail strict
```

## Run the API with Docker
```bash
cp .env.example .env        # fill GROQ_API_KEY
docker compose up --build   # http://localhost:8000/docs
```

```bash
# 1. upload a DB
curl -F "file=@college.db" localhost:8000/databases
# -> {"db_id":"a1b2c3d4e5f6"}

# 2. ask by text
curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
  -d '{"db_id":"a1b2c3d4e5f6","question":"list 5 students with email","guardrail":"strict"}'

# 3. ask by voice (WAV/AIFF/FLAC)
curl -F db_id=a1b2c3d4e5f6 -F guardrail=basic -F audio=@question.wav localhost:8000/ask/voice
```
If `API_KEY` is set, add `-H "X-API-Key: <key>"`.

## Push to GitHub
```bash
git init && git add . && git commit -m "SQL voice agent"
git branch -M main
git remote add origin https://github.com/<you>/sql-voice-agent.git
git push -u origin main
```
The workflow builds and pushes `ghcr.io/<you>/sql-voice-agent:latest`.
Run it anywhere: `docker run -p 8000:8000 -e GROQ_API_KEY=... ghcr.io/<you>/sql-voice-agent:latest`

## Notes
- Live microphone recording only works in the CLI (on your machine). In Docker/API, send an audio file.
- Voice recognition uses Google's free web speech API, so audio leaves your server.
- `off` mode lets the agent modify data. Use `strict` for anything shared.
