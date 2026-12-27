FROM python:3.12-slim

WORKDIR /app
COPY app.py database.py ./
COPY static/ ./static/

ENV HOST=0.0.0.0 \
    PORT=8000 \
    EXPENSE_DB_PATH=/data/expenses.db

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

CMD ["python3", "app.py"]
