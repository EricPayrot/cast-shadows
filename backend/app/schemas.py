"""Pydantic request/response models for the Cast Shadows API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


ShapeKind = Literal["rect", "circle", "triangle", "polygon"]
RotationMode = Literal["fixed", "random", "radial_center", "radial_light"]
CameraMode = Literal["ortho_top"]


class ImportedShapeModel(BaseModel):
    id: str
    kind: ShapeKind = "polygon"
    polygon: list[list[float]]
    center: list[float] | None = None
    meta: dict[str, Any] = Field(default_factory=dict)
    height: float | None = None


class RenderRequest(BaseModel):
    canvas_width: float = Field(800, gt=0)
    canvas_height: float = Field(600, gt=0)
    cols: int = Field(4, ge=1, le=40)
    rows: int = Field(3, ge=1, le=40)
    shape_types: list[ShapeKind] = Field(
        default_factory=lambda: ["rect", "circle", "triangle"]
    )
    cell_scale: float = Field(0.30, ge=0.05, le=1.0)
    size_jitter: float = Field(0.25, ge=0, le=1)
    rect_aspect: float = Field(1.0, ge=0.1, le=10.0)
    rotation_mode: RotationMode = "fixed"
    rotation_deg: float = 0.0
    shape_seed: int = Field(42)
    circle_segments: int = Field(24, ge=8, le=64)

    # Extrusion / 3D
    default_height: float = Field(
        40.0, gt=0, description="Extrusion height (Z) for shapes without an override."
    )
    height_jitter: float = Field(0.0, ge=0, le=1)

    # Light in 3D (ground plane is z=0; light should be above)
    light_x: float = 80.0
    light_y: float = 80.0
    light_z: float = Field(200.0, gt=0)

    # Camera (v1: orthographic top-down; projection is identity XY)
    camera_mode: CameraMode = "ortho_top"

    ground_color: str | None = None
    shape_color: str | None = None
    shadow_color: str | None = None

    imported_shapes: list[ImportedShapeModel] | None = None


class SvgImportRequest(BaseModel):
    svg: str
    circle_segments: int = Field(24, ge=8, le=64)


class SvgImportResponse(BaseModel):
    width: float
    height: float
    shapes: list[ImportedShapeModel]
    shape_count: int


class ShapeModel(BaseModel):
    id: str
    kind: ShapeKind
    polygon: list[list[float]]
    center: list[float]
    height: float
    meta: dict[str, Any] = Field(default_factory=dict)


class LightModel(BaseModel):
    x: float
    y: float
    z: float


class CastShadowModel(BaseModel):
    shape_id: str
    polygon: list[list[float]]
    projected_top: list[list[float]] = Field(default_factory=list)


class CameraModel(BaseModel):
    mode: CameraMode = "ortho_top"


class SceneModel(BaseModel):
    width: float
    height: float
    light: LightModel
    camera: CameraModel
    shapes: list[ShapeModel]


class RenderResponse(BaseModel):
    scene: SceneModel
    cast_shadows: list[CastShadowModel]
    ground_z: float = 0.0
