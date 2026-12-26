#!/usr/bin/env bash
# ==========================================================
# jsearch agent — Launcher Script
# ==========================================================

set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "🚀 Iniciando 'jsearch agent' (Backend FastAPI + Frontend Vite)..."

# Ensure venv exists
if [ ! -d ".venv" ]; then
    echo "Configurando entorno virtual..."
    python3 -m venv .venv
    ./.venv/bin/pip install -r requirements.txt
fi

# Ensure frontend dependencies exist
if [ ! -d "frontend/node_modules" ]; then
    echo "Instalando dependencias de frontend..."
    cd frontend && npm install && cd ..
fi

echo "=========================================================="
echo "⚡ Backend:  http://localhost:8000 (API Docs: http://localhost:8000/docs)"
echo "💻 Frontend: http://localhost:5173"
echo "=========================================================="

# Start backend
PYTHONPATH=. ./.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

# Start frontend
cd frontend
npm run dev -- --host 0.0.0.0 --port 5173 &
FRONTEND_PID=$!
cd ..

cleanup() {
    echo ""
    echo "🛑 Deteniendo jsearch agent..."
    kill $BACKEND_PID 2>/dev/null || true
    kill $FRONTEND_PID 2>/dev/null || true
    exit 0
}

trap cleanup SIGINT SIGTERM EXIT

wait

