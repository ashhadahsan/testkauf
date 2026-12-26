"""Starts the app on this computer:

    uv run --env-file .env python -m walk        then open http://127.0.0.1:8030
"""

import uvicorn

from walk.app import build_app

if __name__ == "__main__":
    uvicorn.run(build_app(), port=8030, log_level="warning")
