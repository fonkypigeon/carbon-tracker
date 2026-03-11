#!/usr/bin/env bash
# CarbonTracker — Linux test runner
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create virtual environment if needed
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
fi

source .venv/bin/activate

echo "📥 Installing dependencies..."
pip install -q -r requirements.txt

echo "🌱 Starting CarbonTracker on http://127.0.0.1:7862 ..."
python app.py
