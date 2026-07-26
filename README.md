# Cast Shadows

Algorithmic graphic app that takes a 2D SVG/grid scene, extrudes footprints into 3D prisms, casts hard shadows from a 3D point light onto the ground plane, and exports a structured SVG.

Sibling of [Shadows](../shadows): same FastAPI + browser shell (scene generate/import, light, ray geometry, SVG export), but focused on **cast shadows** instead of 2D occlusion / lit regions.

## Stack

- **Backend:** Python, FastAPI, Uvicorn
- **Frontend:** Vanilla HTML / CSS / JS with Canvas 2D (orthographic top view)

## Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

From the `backend` directory (with the venv active):

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Open [http://127.0.0.1:8001](http://127.0.0.1:8001).

(Port **8001** by default so it can run beside Shadows on 8000.)

## Usage

1. Adjust grid / extrusion height / light (X, Y, Z) in the left panel.
2. Click **Generate / Render** (or click the canvas to place the light in XY).
3. Optionally **Load SVG** — footprints are extruded with the default height.
4. **Export SVG** downloads named groups: `cast-shadows`, `scene-shapes`, `light-sources`, `camera`.

## Algorithm (v1)

1. Build a 2D scene (grid shapes or imported SVG polygons) on the ground plane `z = 0`.
2. Extrude each footprint into a vertical prism of height `h` (top face at `z = h`).
3. Place a point light at `(x, y, z)` with `z > 0`.
4. Project each prism’s top vertices through the light onto the ground plane.
5. Cast shadow polygon = convex hull of (footprint ∪ projected top).
6. Camera is **orthographic top** — the canvas shows ground-plane XY (footprints + cast shadows). Perspective views can be added later.

## Reused from Shadows

- `geometry.py` — polygons, hulls, SVG primitives
- `svg_import.py` — SVG → polygons
- Frontend shell patterns — collapsible panel, canvas, import/export
- FastAPI layout — `/api/render`, `/api/import-svg`, static frontend
