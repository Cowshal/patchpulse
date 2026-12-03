# PatchPulse website, as run on a Hugging Face Space (Docker SDK, port 7860).
FROM python:3.12-slim

RUN useradd -m -u 1000 user
USER user
ENV PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt gunicorn==23.0.0

COPY --chown=user . .

# One worker only: running checks live in that process's memory. Threads serve everyone else.
CMD ["gunicorn", "--workers", "1", "--threads", "16", "--timeout", "120", "--bind", "0.0.0.0:7860", "app:app"]
