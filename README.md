# Cast Shadows

Extrude a 2D grid/SVG scene into vertical prisms, cast hard shadows from a 3D point light onto the ground plane, and export a structured SVG.

Sibling of [Shadows](https://github.com/EricPayrot/shadows) — same FastAPI + browser shell — but focused on **cast shadows** instead of 2D occlusion.

## Stack

- **Backend:** Python, FastAPI, Uvicorn
- **Frontend:** Vanilla HTML / CSS / JS, Canvas 2D (orthographic top view)

## Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Open [http://127.0.0.1:8001](http://127.0.0.1:8001).

Port **8001** by default so it can run beside Shadows on 8000.

## v1 features

- Grid scene (rect / circle / triangle) or **SVG import**
- Extrusion height + jitter (Z)
- Point light with **X / Y / Z** (canvas click sets X/Y)
- Hard cast shadows = convex hull of footprint ∪ projected top face
- Shadows clipped to the canvas
- Orthographic top view
- Structured **SVG export** (`cast-shadows`, `scene-shapes`, `light-sources`, `camera`)
- Optional overlays: projected top, light rays, height labels

## Algorithm

1. Build 2D footprints on ground plane `z = 0`.
2. Extrude each footprint to a vertical prism of height `h`.
3. Point light at `(x, y, z)` with `z > h`.
4. Project each top vertex through the light onto `z = 0`.
5. Cast shadow polygon = `convex_hull(footprint ∪ projected_top)`, clipped to the canvas.
6. Draw / export in orthographic top view (XY).
