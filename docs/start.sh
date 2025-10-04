#!/bin/bash
# Startup script for the FastAPI server

# Change to script directory
cd "$(dirname "$0")"

# Activate virtual environment
source venv/bin/activate

# Clear shell command cache to ensure venv binaries are used
hash -r

# Verify we're using the venv Python
echo "✅ Using Python: $(which python)"
echo "✅ Using uvicorn: $(which uvicorn)"
echo ""
echo "🚀 Starting server on http://0.0.0.0:8000"
echo "   Press CTRL+C to stop"
echo ""

# Start the server using python -m to guarantee venv usage
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
