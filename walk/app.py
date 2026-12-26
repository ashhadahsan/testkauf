"""The web server: the page, and the story of each run line by line.

It is made for one person on one computer. There is no login, so do not put it on the internet.
"""

import json
import os
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, NonNegativeInt

from walk.desk import LIMIT, ROOT, RUN, RUNS, SHOP, WHOLE, Desk, Run, shop_of

LOCKED = {"03", "07", "09"}  # nobody looks at these three until the big test in step 7
NUMBERS = [n for f in sorted(SHOP.glob("shops/*.json")) if (n := f.stem) not in LOCKED]


class Start(BaseModel):
    shop: Literal[*NUMBERS]


class Said(BaseModel):
    id: str
    say: Literal["agree", "no", "again"]
    note: str = ""


def build_app(root: Path = RUNS, make: Callable[..., Any] | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with Desk.open(root, make) as app.state.desk:
            yield

    app = FastAPI(title="Testkauf", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def only_own_page(request: Request, call_next: Callable) -> Any:
        """Another website open in the same browser must not start runs that cost money."""
        if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
            return JSONResponse({"detail": "Only Testkauf's own page may do this"}, 403)
        return await call_next(request)

    @app.exception_handler(ValueError)
    async def explain(_: Request, e: ValueError) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 422)

    def ready() -> bool:
        return bool(make or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))

    def need_key() -> None:
        if not ready():
            raise ValueError("There is no key for an AI model yet. Put GEMINI_API_KEY into the file .env and start the app again.")

    def known(run_id: str) -> Run:
        if not RUN.fullmatch(run_id) or run_id not in app.state.desk.runs:
            raise HTTPException(404, "There is no such test")
        return app.state.desk.runs[run_id]

    @app.get("/api/status")
    async def status() -> dict:
        desk = app.state.desk
        return {"ready": ready(), "limit": LIMIT, "whole": WHOLE, "spent": desk.whole.spent,
                "shops": [shop_of(n) for n in NUMBERS], "runs": desk.list()}

    @app.post("/api/runs", dependencies=[Depends(need_key)])
    async def start(body: Start) -> dict:
        return {"id": app.state.desk.start(body.shop)}

    @app.get("/api/runs/{run_id}/events")
    async def events(run_id: str, after: NonNegativeInt = 0) -> StreamingResponse:
        known(run_id)

        async def lines() -> AsyncIterator[str]:
            async for event in app.state.desk.follow(run_id, after):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        return StreamingResponse(lines(), media_type="application/x-ndjson")

    @app.get("/api/runs/{run_id}/pictures/{name:path}")
    async def picture(run_id: str, name: str) -> FileResponse:
        file = known(run_id).folder / name
        if not re.fullmatch(r"[a-z]+/\d+\.jpg", name) or not file.is_file():
            raise HTTPException(404, "There is no such picture")
        return FileResponse(file, headers={"cache-control": "no-cache"})  # who starts again uses the same names

    @app.post("/api/runs/{run_id}/answers", dependencies=[Depends(need_key)])
    async def answer(run_id: str, body: Said) -> dict:
        known(run_id)
        app.state.desk.answer(run_id, body.id, body.say, body.note)
        return {}

    @app.post("/api/runs/{run_id}/go", dependencies=[Depends(need_key)])
    async def go_on(run_id: str) -> dict:
        known(run_id)
        app.state.desk.go_on(run_id)
        return {}

    @app.post("/api/runs/{run_id}/stop")
    async def stop(run_id: str) -> dict:
        known(run_id)
        await app.state.desk.stop(run_id)
        return {}

    app.mount("/shop", StaticFiles(directory=SHOP, html=True))
    if (ROOT / "web" / "dist").exists():
        app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True))
    return app
