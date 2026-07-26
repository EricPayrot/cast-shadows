"""FastAPI entrypoint: API + static frontend."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .pipeline import render_scene
from .schemas import (
    ImportedShapeModel,
    RenderRequest,
    RenderResponse,
    SvgImportRequest,
    SvgImportResponse,
)
from .svg_import import parse_svg

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"

app = FastAPI(title="Cast Shadows", version="0.1.0")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "cast-shadows"}


@app.post("/api/render", response_model=RenderResponse)
def render(params: RenderRequest) -> RenderResponse:
    return render_scene(params)


@app.post("/api/import-svg", response_model=SvgImportResponse)
def import_svg(body: SvgImportRequest) -> SvgImportResponse:
    try:
        imported = parse_svg(body.svg, circle_segments=body.circle_segments)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    shapes = [
        ImportedShapeModel(
            id=s.id,
            kind=s.kind,
            polygon=[[x, y] for x, y in s.polygon],
            center=[s.center[0], s.center[1]],
            meta=s.meta,
            height=None,
        )
        for s in imported.shapes
    ]
    return SvgImportResponse(
        width=imported.width,
        height=imported.height,
        shapes=shapes,
        shape_count=len(shapes),
    )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(FRONTEND / "index.html")


app.mount("/", StaticFiles(directory=str(FRONTEND), html=False), name="frontend")
