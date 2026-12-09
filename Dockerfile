FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app

COPY backend/demo/requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY backend/demo/main.py .
COPY backend/demo/prompts/companion.txt prompts/companion.txt

USER 10001:10001
EXPOSE 8080
CMD ["functions-framework", "--target", "api", "--source", "main.py"]
