#!/usr/bin/env bash
set -e

echo "Starting Lumen..."

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PYTHON="$SCRIPT_DIR/backend/venv/bin/python"

# Start Backend
echo "Starting backend (FastAPI)..."
cd "$SCRIPT_DIR/backend"
"$BACKEND_PYTHON" -m uvicorn main:app --reload &
BACKEND_PID=$!

# Start Frontend
echo "Starting frontend (Vite)..."
cd "$SCRIPT_DIR/frontend-v2"
npm run dev &
FRONTEND_PID=$!

echo ""
echo "Services started!"
echo "  Backend:  http://localhost:8000"
echo "  Frontend: http://localhost:5173"
echo ""
echo "Press Ctrl+C to stop both services."

# Trap Ctrl+C to kill both processes
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM
wait
