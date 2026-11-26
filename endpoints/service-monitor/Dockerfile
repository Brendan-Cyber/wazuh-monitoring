FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY monitor.py /app/monitor.py

ENTRYPOINT ["python", "/app/monitor.py"]
