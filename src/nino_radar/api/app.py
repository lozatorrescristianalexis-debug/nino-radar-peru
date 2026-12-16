"""Aplicación FastAPI principal para nino-radar-peru (uvicorn nino_radar.api.app:app)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from nino_radar.api import climate, reference, status, territories
from nino_radar.api.store import RadarStore

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[3]


def create_app(
    project_root: Path | None = None,
    *,
    reports_dir: Path | None = None,
    processed_dir: Path | None = None,
    web_dir: Path | None = None,
) -> FastAPI:
    root = project_root or DEFAULT_PROJECT_ROOT
    rep_dir = reports_dir or (root / "reports")
    proc_dir = processed_dir or (root / "data" / "processed")
    ui_dir = web_dir or (root / "web")

    application = FastAPI(
        title="Niño Radar Peru API",
        description=(
            "Unsupervised El Niño regional impact radar for Peru: "
            "climate regimes, anomaly detection, drift monitoring, and ENSO indices."
        ),
        version="0.1.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    store = RadarStore(reports_dir=rep_dir, processed_dir=proc_dir)
    application.state.store = store
    for module in (status, reference, climate, territories):
        application.include_router(module.build_router(store))

    if ui_dir.exists():
        application.mount("/static", StaticFiles(directory=str(ui_dir)), name="static")

        @application.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(ui_dir / "index.html")

    return application


app = create_app()
