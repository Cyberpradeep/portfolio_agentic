import importlib.util
import os
import sys
import uvicorn

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(CURRENT_DIR, "base_pipeline", "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Load base_pipeline/backend/app.py under a unique module name to avoid circular import with root app.py
_spec = importlib.util.spec_from_file_location(
    "portfolio_backend_app",
    os.path.join(BACKEND_DIR, "app.py"),
)
_backend_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_backend_module)
app = _backend_module.app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run(app, host="0.0.0.0", port=port)
