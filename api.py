"""FastAPI service. Docs at /docs.

POST   /databases           upload a .db file  -> {db_id}
GET    /databases           list uploaded DBs
DELETE /databases/{db_id}   remove one
POST   /ask                 text question
POST   /ask/voice           WAV audio question
"""
import os
import uuid

import speech_recognition as sr
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel

from core import GUARDRAILS, ask, get_agent, is_exit

DATA_DIR = os.getenv("DATA_DIR", "data")
MAX_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))
API_KEY = os.getenv("API_KEY")  # optional; if set, clients must send X-API-Key
SQLITE_MAGIC = b"SQLite format 3\x00"
os.makedirs(DATA_DIR, exist_ok=True)

app = FastAPI(title="SQL Voice Agent")


def auth(x_api_key: str | None = Header(default=None)):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(401, "Invalid or missing X-API-Key")


def db_path(db_id: str) -> str:
    if not db_id.isalnum():
        raise HTTPException(400, "Bad db_id")
    path = os.path.join(DATA_DIR, f"{db_id}.db")
    if not os.path.exists(path):
        raise HTTPException(404, "Database not found. Upload it first.")
    return path


def check_guardrail(g: str):
    if g not in GUARDRAILS:
        raise HTTPException(400, f"guardrail must be one of {list(GUARDRAILS)}")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/databases", dependencies=[Depends(auth)])
async def upload_database(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {MAX_MB} MB")
    if not content.startswith(SQLITE_MAGIC):
        raise HTTPException(400, "Not a valid SQLite database file")
    db_id = uuid.uuid4().hex[:12]
    with open(os.path.join(DATA_DIR, f"{db_id}.db"), "wb") as f:
        f.write(content)
    return {"db_id": db_id, "filename": file.filename}


@app.get("/databases", dependencies=[Depends(auth)])
def list_databases():
    return {"databases": [f[:-3] for f in os.listdir(DATA_DIR) if f.endswith(".db")]}


@app.delete("/databases/{db_id}", dependencies=[Depends(auth)])
def delete_database(db_id: str):
    os.remove(db_path(db_id))
    get_agent.cache_clear()
    return {"deleted": db_id}


class AskIn(BaseModel):
    db_id: str
    question: str
    guardrail: str = "basic"


@app.post("/ask", dependencies=[Depends(auth)])
def ask_text(body: AskIn):
    check_guardrail(body.guardrail)
    if is_exit(body.question):
        return {"answer": "exit", "exit": True}
    return {"answer": ask(body.question, db_path(body.db_id), body.guardrail)}


@app.post("/ask/voice", dependencies=[Depends(auth)])
async def ask_voice(
    db_id: str = Form(...),
    guardrail: str = Form("basic"),
    audio: UploadFile = File(..., description="WAV, AIFF or FLAC"),
):
    check_guardrail(guardrail)
    path = db_path(db_id)
    tmp = os.path.join(DATA_DIR, f"tmp_{uuid.uuid4().hex}")
    try:
        with open(tmp, "wb") as f:
            f.write(await audio.read())
        r = sr.Recognizer()
        with sr.AudioFile(tmp) as src:
            data = r.record(src)
        text = r.recognize_google(data, language="en-IN")
    except sr.UnknownValueError:
        raise HTTPException(422, "Could not understand audio")
    except (ValueError, sr.RequestError) as e:
        raise HTTPException(400, f"Audio error (use WAV/AIFF/FLAC): {e}")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    if is_exit(text):
        return {"transcript": text, "answer": "exit", "exit": True}
    return {"transcript": text, "answer": ask(text, path, guardrail)}
