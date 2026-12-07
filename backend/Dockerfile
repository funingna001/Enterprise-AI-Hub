FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/backend
COPY backend/requirements.txt .
COPY packages/deeprag /srv/packages/deeprag
COPY packages/agentcore /srv/packages/agentcore
RUN pip install --no-cache-dir /srv/packages/deeprag /srv/packages/agentcore -r requirements.txt && useradd --system --uid 10001 hub
COPY backend/app app
COPY backend/migrations migrations
COPY backend/scripts scripts
COPY backend/alembic.ini .
USER hub
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/api", "--no-access-log"]
