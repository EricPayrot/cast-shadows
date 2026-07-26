(() => {
  const canvas = document.getElementById("scene");
  const ctx = canvas.getContext("2d");
  const statusEl = document.getElementById("status");
  const renderBtn = document.getElementById("render_btn");
  const svgFileInput = document.getElementById("svg_file_input");

  let lastResult = null;
  /** @type {{ width: number, height: number, shapes: any[], filename: string } | null} */
  let importedSvg = null;

  function num(id) {
    return Number(document.getElementById(id).value);
  }

  function getSceneSource() {
    const selected = document.querySelector('input[name="scene_source"]:checked');
    return selected ? selected.value : "grid";
  }

  function syncClearImportButton() {
    document.getElementById("clear_svg_btn").disabled = !importedSvg;
  }

  function syncSceneSourceUI() {
    const source = getSceneSource();
    const isSvg = source === "svg";
    document.getElementById("grid_scene_controls").hidden = isSvg;
    document.getElementById("svg_scene_controls").hidden = !isSvg;
    if (isSvg) {
      document.getElementById("import_status").textContent = importedSvg
        ? `Loaded: ${importedSvg.filename} (${importedSvg.shapes.length} shapes, ${Math.round(importedSvg.width)}×${Math.round(importedSvg.height)})`
        : "No SVG loaded.";
    }
    syncClearImportButton();
  }

  function syncRotationControls() {
    const mode = document.getElementById("rotation_mode").value;
    const fixedLabel = document.getElementById("rotation_deg_label");
    fixedLabel.style.opacity = mode === "fixed" ? "1" : "0.45";
    document.getElementById("rotation_deg").disabled = mode !== "fixed";
  }

  function collectParams() {
    const types = [];
    if (document.getElementById("type_rect").checked) types.push("rect");
    if (document.getElementById("type_circle").checked) types.push("circle");
    if (document.getElementById("type_triangle").checked) types.push("triangle");
    if (types.length === 0) types.push("rect");

    const params = {
      canvas_width: num("canvas_width"),
      canvas_height: num("canvas_height"),
      cols: num("cols"),
      rows: num("rows"),
      shape_types: types,
      cell_scale: num("cell_scale_pct") / 100,
      size_jitter: num("size_jitter"),
      rect_aspect: num("rect_aspect"),
      rotation_mode: document.getElementById("rotation_mode").value,
      rotation_deg: num("rotation_deg"),
      shape_seed: num("shape_seed"),
      circle_segments: num("circle_segments"),
      default_height: num("default_height"),
      height_jitter: num("height_jitter"),
      light_x: num("light_x"),
      light_y: num("light_y"),
      light_z: num("light_z"),
      camera_mode: document.getElementById("camera_mode").value,
    };

    if (getSceneSource() === "svg" && importedSvg && importedSvg.shapes.length > 0) {
      params.imported_shapes = importedSvg.shapes;
      params.canvas_width = importedSvg.width;
      params.canvas_height = importedSvg.height;
    }

    return params;
  }

  function drawPolygon(poly, fillStyle, strokeStyle) {
    if (!poly || poly.length < 2) return;
    ctx.beginPath();
    ctx.moveTo(poly[0][0], poly[0][1]);
    for (let i = 1; i < poly.length; i++) {
      ctx.lineTo(poly[i][0], poly[i][1]);
    }
    ctx.closePath();
    if (fillStyle) {
      ctx.fillStyle = fillStyle;
      ctx.fill();
    }
    if (strokeStyle) {
      ctx.strokeStyle = strokeStyle;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }

  function drawLight(light) {
    const { x, y, z } = light;
    ctx.save();
    ctx.strokeStyle = "#ffe566";
    ctx.fillStyle = "#ffe566";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(x, y, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(x - 12, y);
    ctx.lineTo(x + 12, y);
    ctx.moveTo(x, y - 12);
    ctx.lineTo(x, y + 12);
    ctx.stroke();
    ctx.font = "11px system-ui, sans-serif";
    ctx.fillText(`L z=${Math.round(z)}`, x + 10, y - 10);
    ctx.restore();
  }

  function drawResult(result) {
    const groundColor = document.getElementById("ground_color").value;
    const shapeColor = document.getElementById("shape_color").value;
    const shadowColor = document.getElementById("shadow_color").value;
    const { scene, cast_shadows } = result;

    canvas.width = scene.width;
    canvas.height = scene.height;

    ctx.fillStyle = groundColor;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Shadows under shapes (ground plane, ortho top)
    for (const shadow of cast_shadows || []) {
      drawPolygon(shadow.polygon, shadowColor, null);
    }

    for (const shape of scene.shapes) {
      drawPolygon(shape.polygon, shapeColor, "#555555");
    }
    for (const shape of scene.shapes) {
      drawPolygon(shape.polygon, null, "#777777");
    }

    drawLight(scene.light);
  }

  function escapeXml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&apos;");
  }

  function pointsAttr(poly) {
    return poly.map(([x, y]) => `${x},${y}`).join(" ");
  }

  function buildSvg(result) {
    const groundColor = document.getElementById("ground_color").value;
    const shapeColor = document.getElementById("shape_color").value;
    const shadowColor = document.getElementById("shadow_color").value;
    const { scene, cast_shadows } = result;
    const w = scene.width;
    const h = scene.height;
    const light = scene.light;

    const parts = [];
    parts.push(
      `<?xml version="1.0" encoding="UTF-8"?>`,
      `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" id="cast-shadows-export">`
    );

    parts.push(
      `  <g id="background">`,
      `    <rect id="ground-plane" x="0" y="0" width="${w}" height="${h}" fill="${escapeXml(groundColor)}" data-z="0" />`,
      `  </g>`
    );

    parts.push(
      `  <g id="cast-shadows" data-layer="cast-shadows" data-light-x="${light.x}" data-light-y="${light.y}" data-light-z="${light.z}">`
    );
    (cast_shadows || []).forEach((shadow, i) => {
      parts.push(
        `    <polygon id="cast-shadow-${escapeXml(shadow.shape_id)}" class="cast-shadow" points="${pointsAttr(shadow.polygon)}" fill="${escapeXml(shadowColor)}" stroke="none" data-shape-id="${escapeXml(shadow.shape_id)}" />`
      );
    });
    parts.push(`  </g>`);

    parts.push(`  <g id="scene-shapes" data-layer="scene-shapes">`);
    for (const shape of scene.shapes) {
      const hz = shape.height ?? 0;
      parts.push(
        `    <g id="shape-${escapeXml(shape.id)}" data-shape-id="${escapeXml(shape.id)}" data-kind="${escapeXml(shape.kind || "shape")}" data-height="${hz}">`,
        `      <polygon class="shape-footprint" points="${pointsAttr(shape.polygon)}" fill="${escapeXml(shapeColor)}" stroke="#555555" stroke-width="1" />`,
        `    </g>`
      );
    }
    parts.push(`  </g>`);

    parts.push(
      `  <g id="light-sources" data-layer="light-sources">`,
      `    <g id="light-source-1" data-x="${light.x}" data-y="${light.y}" data-z="${light.z}">`,
      `      <circle class="light-disc" cx="${light.x}" cy="${light.y}" r="6" fill="#ffe566" stroke="#ffe566" />`,
      `      <line x1="${light.x - 12}" y1="${light.y}" x2="${light.x + 12}" y2="${light.y}" stroke="#ffe566" stroke-width="1.5" />`,
      `      <line x1="${light.x}" y1="${light.y - 12}" x2="${light.x}" y2="${light.y + 12}" stroke="#ffe566" stroke-width="1.5" />`,
      `      <text x="${light.x + 10}" y="${light.y - 10}" fill="#ffe566" font-size="11" font-family="system-ui,sans-serif">L z=${Math.round(light.z)}</text>`,
      `    </g>`,
      `  </g>`
    );

    parts.push(
      `  <g id="camera" data-layer="camera" data-mode="${escapeXml(scene.camera?.mode || "ortho_top")}" />`
    );

    parts.push(`</svg>`);
    return parts.join("\n");
  }

  function exportSvg() {
    if (!lastResult) {
      statusEl.textContent = "Render a scene before exporting.";
      return;
    }
    try {
      const svg = buildSvg(lastResult);
      const blob = new Blob([svg], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
      a.href = url;
      a.download = `cast-shadows-${stamp}.svg`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      statusEl.textContent = `Exported ${a.download}`;
    } catch (err) {
      console.error(err);
      statusEl.textContent = `Export error: ${err.message || err}`;
    }
  }

  async function render() {
    const params = collectParams();
    statusEl.textContent = "Rendering…";
    try {
      const res = await fetch("/api/render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(params),
      });
      if (!res.ok) {
        const detail = await res.text();
        throw new Error(detail || res.statusText);
      }
      lastResult = await res.json();
      drawResult(lastResult);
      const n = (lastResult.cast_shadows || []).length;
      statusEl.textContent = `Rendered ${lastResult.scene.shapes.length} shapes → ${n} cast shadows (ortho top).`;
    } catch (err) {
      console.error(err);
      statusEl.textContent = `Error: ${err.message || err}`;
    }
  }

  async function loadSvgFile(file) {
    const text = await file.text();
    statusEl.textContent = "Importing SVG…";
    const res = await fetch("/api/import-svg", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        svg: text,
        circle_segments: num("circle_segments"),
      }),
    });
    if (!res.ok) {
      const detail = await res.text();
      throw new Error(detail || res.statusText);
    }
    const data = await res.json();
    const oldW = num("canvas_width") || data.width;
    const oldH = num("canvas_height") || data.height;
    const newW = data.width;
    const newH = data.height;
    const lx = num("light_x") * (newW / oldW);
    const ly = num("light_y") * (newH / oldH);

    importedSvg = {
      width: data.width,
      height: data.height,
      shapes: data.shapes,
      filename: file.name,
    };
    document.getElementById("canvas_width").value = String(Math.round(newW));
    document.getElementById("canvas_height").value = String(Math.round(newH));
    document.getElementById("light_x").value = lx.toFixed(1);
    document.getElementById("light_y").value = ly.toFixed(1);
    document.getElementById("source_svg").checked = true;
    syncSceneSourceUI();
    await render();
  }

  renderBtn.addEventListener("click", render);
  document.getElementById("export_svg_btn").addEventListener("click", exportSvg);
  document.getElementById("load_svg_btn").addEventListener("click", () => {
    svgFileInput.click();
  });
  svgFileInput.addEventListener("change", () => {
    const file = svgFileInput.files && svgFileInput.files[0];
    if (!file) return;
    loadSvgFile(file).catch((err) => {
      console.error(err);
      statusEl.textContent = `Import error: ${err.message || err}`;
    });
    svgFileInput.value = "";
  });
  document.getElementById("clear_svg_btn").addEventListener("click", () => {
    importedSvg = null;
    document.getElementById("source_grid").checked = true;
    syncSceneSourceUI();
    render();
  });

  canvas.addEventListener("click", (ev) => {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const x = (ev.clientX - rect.left) * scaleX;
    const y = (ev.clientY - rect.top) * scaleY;
    document.getElementById("light_x").value = x.toFixed(1);
    document.getElementById("light_y").value = y.toFixed(1);
    render();
  });

  [
    "ground_color",
    "shape_color",
    "shadow_color",
  ].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => {
      if (lastResult) drawResult(lastResult);
    });
  });

  document.getElementById("rotation_mode").addEventListener("change", () => {
    syncRotationControls();
  });

  document.querySelectorAll('input[name="scene_source"]').forEach((el) => {
    el.addEventListener("change", () => {
      syncSceneSourceUI();
      if (getSceneSource() === "svg" && !importedSvg) {
        statusEl.textContent = "Choose Load SVG… to import a file.";
      }
    });
  });

  syncRotationControls();
  syncSceneSourceUI();
  render();
})();
