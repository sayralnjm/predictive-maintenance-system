"""
Intelligent Predictive Maintenance System — application entry point.

Run:  uvicorn main:app --reload
Docs: http://127.0.0.1:8000/docs

This file only wires the pieces together; each team member's code lives in
its own module (see docs/TEAM_TASKS.md):

    backend/database/   Member 1  storage, history & delete APIs
    backend/ml/         Member 2  datasets, training, inference
    backend/api/ + services/  Member 3  FastAPI, schemas, predict & upload, auth
    static/             Members 4, 5, 6  single-page frontend

Owner: Member 3 — Backend API & Integration Developer
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend import config
from backend.api import routes_auth, routes_history, routes_prediction
from backend.database import init_db
from backend.services.prediction_service import bootstrap_models


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()            # Member 1 (also seeds the default admin account on first run)
    bootstrap_models()   # Member 2 models, orchestrated by Member 3
    yield


app = FastAPI(
    title="Intelligent Predictive Maintenance System",
    version="1.0.0",
    description="Classifies equipment as Normal or At-Risk from sensor readings using scikit-learn models.",
    lifespan=lifespan,
)

# Every data / ML endpoint requires a signed-in user (see routes_auth.require_user);
# /api/health and /api/auth/login stay public.
protected = [Depends(routes_auth.require_user)]
app.include_router(routes_auth.router)
app.include_router(routes_prediction.router, dependencies=protected)
app.include_router(routes_history.router, dependencies=protected)
app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")


# The page and its ES modules must always be revalidated. Without this header a
# browser may keep an old copy of a module (e.g. utils.js) for days and combine
# it with a newer app.js; the import then fails and nothing on the page responds.
# "no-cache" still allows fast 304 Not Modified answers via the ETag.
@app.middleware("http")
async def no_stale_frontend(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(config.STATIC_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
