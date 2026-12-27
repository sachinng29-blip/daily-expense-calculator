#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "Starting Daily Expense Calculator..."
if command -v open >/dev/null 2>&1; then
  (sleep 1 && open "http://127.0.0.1:8000") &
elif command -v xdg-open >/dev/null 2>&1; then
  (sleep 1 && xdg-open "http://127.0.0.1:8000") &
fi
exec python3 app.py
