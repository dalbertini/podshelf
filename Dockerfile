FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Base SQLite et fichiers audio hors conteneur (volumes)
ENV PODCAST_DB=/data/library.db \
    PODCAST_AUDIO_ROOT=/audio

VOLUME ["/data", "/audio"]

EXPOSE 5000

CMD ["python", "app.py"]
