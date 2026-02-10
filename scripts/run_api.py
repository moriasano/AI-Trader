"""Start the AI Trader API with uvicorn. Used by npm run dev:api.
Ensures the project root is cwd and first on sys.path so the API uses the same
ai_trader package (and same DB file) as streamlit run app.py.
"""
import sys
from pathlib import Path

def _log(msg: str) -> None:
    print(msg, flush=True)

if __name__ == "__main__":
    try:
        _log("Starting AI Trader API...")
        # Project root = parent of scripts/
        _repo_root = Path(__file__).resolve().parent.parent
        if str(_repo_root) not in sys.path:
            sys.path.insert(0, str(_repo_root))
        import os
        os.chdir(_repo_root)
        _log(f"Using project root: {_repo_root}")

        import uvicorn
        _log("API will be at http://127.0.0.1:8000 (and http://localhost:8000)")
        uvicorn.run(
            "api.main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
        )
    except Exception as e:
        _log(f"API failed to start: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
