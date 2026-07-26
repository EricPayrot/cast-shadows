"""End-to-end: scene → extrude → cast shadows → response."""

from __future__ import annotations

from .cast import cast_shadows
from .extrude import extrude_shapes
from .scene import generate_grid, scene_from_imported
from .schemas import (
    CameraModel,
    CastShadowModel,
    LightModel,
    RenderRequest,
    RenderResponse,
    SceneModel,
    ShapeModel,
)


def render_scene(params: RenderRequest) -> RenderResponse:
    if params.imported_shapes:
        scene = scene_from_imported(params)
    else:
        scene = generate_grid(params)

    prisms = extrude_shapes(scene.shapes, ground_z=scene.ground_z)
    shadows = cast_shadows(
        prisms,
        scene.light,
        ground_z=scene.ground_z,
        canvas_width=scene.width,
        canvas_height=scene.height,
    )

    return RenderResponse(
        scene=SceneModel(
            width=scene.width,
            height=scene.height,
            light=LightModel(
                x=scene.light.x,
                y=scene.light.y,
                z=scene.light.z,
            ),
            camera=CameraModel(mode=scene.camera_mode),  # type: ignore[arg-type]
            shapes=[
                ShapeModel(
                    id=s.id,
                    kind=s.kind,
                    polygon=[[x, y] for x, y in s.polygon],
                    center=[s.center[0], s.center[1]],
                    height=s.height,
                    meta=s.meta,
                )
                for s in scene.shapes
            ],
        ),
        cast_shadows=[
            CastShadowModel(
                shape_id=sh.shape_id,
                polygon=[[x, y] for x, y in sh.polygon],
                projected_top=[[x, y] for x, y in sh.projected_top],
            )
            for sh in shadows
        ],
        ground_z=scene.ground_z,
    )
