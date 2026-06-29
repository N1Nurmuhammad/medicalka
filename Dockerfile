# --- build stage: install deps into an isolated prefix ---
FROM python:3.11-slim AS builder

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# --- runtime stage: copy only the installed packages + app code ---
FROM python:3.11-slim

WORKDIR /srv
COPY --from=builder /install /usr/local

COPY app ./app
COPY alembic.ini ./alembic.ini
COPY entrypoint.sh ./entrypoint.sh
RUN chmod +x entrypoint.sh

EXPOSE 8000

# DATABASE_URL / JWT_SECRET / ADMIN_TOKEN are provided at runtime, never baked in.
# entrypoint runs `alembic upgrade head` then starts uvicorn.
CMD ["./entrypoint.sh"]
