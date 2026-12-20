import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.join(current_dir, "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import uvicorn

if __name__ == "__main__":
    port_str = os.environ.get("X_ZOHO_CATALYST_LISTEN_PORT") or os.environ.get("PORT") or "9000"
    try:
        port = int(port_str)
    except ValueError:
        port = 9000

    print(f"[RUNNER] Starting Uvicorn on 0.0.0.0:{port}...")
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=port,
        app_dir=backend_dir,
        workers=1,
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_level="info",
    )
