FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt backend/requirements-pet.txt ./backend/
RUN python -m pip install --no-cache-dir -r backend/requirements.txt -r backend/requirements-pet.txt
COPY backend/app.py backend/device_auth.py backend/firestore_service.py backend/gemini_client.py backend/pet_firestore.py backend/pet_logic.py backend/pet_service.py ./backend/

USER 10001:10001
EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn --bind \"0.0.0.0:${PORT:-8080}\" --workers 1 --threads 4 'backend.app:create_app()'"]
