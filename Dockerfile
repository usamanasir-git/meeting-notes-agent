FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Set AUDIO=1 to include local transcription (faster-whisper): docker build --build-arg AUDIO=1 .
ARG AUDIO=0
COPY pyproject.toml README.md ./
COPY notes_agent ./notes_agent
RUN if [ "$AUDIO" = "1" ]; then pip install --no-cache-dir ".[audio]"; else pip install --no-cache-dir .; fi

COPY examples ./examples
RUN useradd --create-home app
USER app

EXPOSE 8000
CMD ["uvicorn", "notes_agent.main:app", "--host", "0.0.0.0", "--port", "8000"]
