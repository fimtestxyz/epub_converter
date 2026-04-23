#!/bin/bash

# EPUB to Markdown Converter - Service Orchestrator
# This script starts the Redis-dependent backend, the Celery worker, and the Next.js frontend.

# Configuration
LOG_DIR="tmp/logs"
mkdir -p "$LOG_DIR"

echo "🚀 Starting EPUB Converter Services..."

# 1. Check Dependencies
if ! command -v uv &> /dev/null; then
    echo "❌ Error: 'uv' is not installed. Please install it to run Python services."
    exit 1
fi

if ! command -v npm &> /dev/null; then
    echo "❌ Error: 'npm' is not installed. Please install it to run the frontend."
    exit 1
fi

if ! redis-cli ping &> /dev/null; then
    echo "⚠️ Warning: Redis is not running. Attempting to start redis-server..."
    if command -v redis-server &> /dev/null; then
        redis-server --daemonize yes
        sleep 2
        if ! redis-cli ping &> /dev/null; then
            echo "❌ Error: Could not start Redis. Please start it manually."
            exit 1
        fi
        echo "✅ Redis started in daemon mode."
    else
        echo "❌ Error: Redis is not installed or not in PATH."
        exit 1
    fi
else
    echo "✅ Redis is already running."
fi

# 2. Start Backend API
echo "📡 Starting Backend API (port 8000)..."
uv run uvicorn backend.main:app --port 8000 > "$LOG_DIR/backend.log" 2>&1 &
BACKEND_PID=$!

# 3. Start Celery Worker
echo "⚙️ Starting Celery Worker..."
uv run celery -A backend.worker worker --loglevel=info > "$LOG_DIR/worker.log" 2>&1 &
WORKER_PID=$!

# 4. Start Frontend
echo "💻 Starting Frontend (port 3000)..."
(cd frontend && npm run dev) > "$LOG_DIR/frontend.log" 2>&1 &
FRONTEND_PID=$!

echo "-------------------------------------------------------"
echo "✨ All services are launching!"
echo "🔗 Frontend:    http://localhost:3000"
echo "🔗 API Docs:    http://localhost:8000/docs"
echo "📂 Logs:         $LOG_DIR/"
echo "-------------------------------------------------------"
echo "Press Ctrl+C to stop all services."

# Cleanup on exit
cleanup() {
    echo -e "\n🛑 Stopping services..."
    kill $BACKEND_PID $WORKER_PID $FRONTEND_PID 2>/dev/null
    echo "✅ Done."
    exit
}

trap cleanup SIGINT SIGTERM

wait
