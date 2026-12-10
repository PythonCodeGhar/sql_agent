FROM python:3.12-slim

# flac: needed by SpeechRecognition to send audio to Google; libportaudio2: sounddevice import
RUN apt-get update && apt-get install -y --no-install-recommends flac libportaudio2 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY core.py api.py cli.py ./
RUN useradd -m app && mkdir -p /app/data && chown -R app /app
USER app

ENV DATA_DIR=/app/data
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
