# How to Start the Server

## ⚠️ IMPORTANT: Always Use One of These Methods

### Method 1: Use the Startup Script (EASIEST) ✅
```bash
./start.sh
```

### Method 2: Clear Cache & Run
```bash
source venv/bin/activate
hash -r  # Clear command cache
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Method 3: Use Python Module (GUARANTEED) ✅
```bash
source venv/bin/activate
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Method 4: Use Full Path (GUARANTEED) ✅
```bash
venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## ❌ DON'T DO THIS:
```bash
# This might use system uvicorn instead of venv!
source venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Troubleshooting

### If you see: `ModuleNotFoundError: No module named 'supabase_auth'`
**Problem:** You're using system Python, not venv Python

**Solution:**
1. Close your terminal
2. Open a new terminal
3. Run `./start.sh`

### If you see: `TypeError: Client.__init__() got an unexpected keyword argument 'proxy'`
**Problem:** Old packages from system Python

**Solution:** Same as above - use `./start.sh`

## Server URLs
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Frontend: http://localhost:8080
