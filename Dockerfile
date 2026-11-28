FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# State (watch history, replay clock, chat jobs, new LLM cache entries) lives on Maritime's persistent disk.
ENV COUNTERPLAY_STATE=/data/counterplay \
    PYTHONUNBUFFERED=1
CMD ["python", "-m", "counterplay.agent.server"]
