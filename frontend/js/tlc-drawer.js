/* Interactive SVG TLC plate drawer with crisp selection, smooth drag-to-Rf, explicit numeric controls & intensity presets */
window.TLCStudio = (() => {
  const VIS_THEMES = {
    UV254: { bg: "#d9f99d", border: "#65a30d", line: "#4d7c0f", text: "#1a2e05", spotDefault: "#1f2937", label: "UV 254 nm" },
    UV365: { bg: "#1e1b4b", border: "#4338ca", line: "#818cf8", text: "#e0e7ff", spotDefault: "#38bdf8", label: "UV 365 nm" },
    CAM: { bg: "#eff6ff", border: "#3b82f6", line: "#1d4ed8", text: "#1e3a8a", spotDefault: "#1e40af", label: "CAM (Hanessian's Stain)" },
    Anisaldehyde: { bg: "#fff1f2", border: "#f43f5e", line: "#be123c", text: "#881337", spotDefault: "#9d174d", label: "p-Anisaldehyde Stain" },
    KMnO4: { bg: "#d8b4fe", border: "#7e22ce", line: "#581c87", text: "#3b0764", spotDefault: "#facc15", label: "KMnO₄ Stain" },
    PMA: { bg: "#fef08a", border: "#ca8a04", line: "#854d0e", text: "#422006", spotDefault: "#1d4ed8", label: "Phosphomolybdic Acid (PMA)" },
    Vanillin: { bg: "#fed7aa", border: "#ea580c", line: "#9a3412", text: "#431407", spotDefault: "#7c2d12", label: "Vanillin Stain" },
    Ninhydrin: { bg: "#fdf2f8", border: "#db2777", line: "#9d174d", text: "#500724", spotDefault: "#9333ea", label: "Ninhydrin" },
    I2: { bg: "#fef3c7", border: "#b45309", line: "#78350f", text: "#451a03", spotDefault: "#92400e", label: "I₂ Vapor" },
  };

  const SPOT_COLOR_PRESETS = [
    { hex: "", name: "Auto", title: "跟随显色剂默认颜色 (Auto)" },
    { hex: "#1e40af", name: "Deep Blue", title: "深蓝 / Deep Blue" },
    { hex: "#0284c7", name: "Sky Blue", title: "天蓝 / Sky Blue" },
    { hex: "#0f766e", name: "Teal", title: "青绿 / Teal" },
    { hex: "#15803d", name: "Green", title: "绿色 / Green" },
    { hex: "#eab308", name: "Yellow", title: "黄色 / Yellow" },
    { hex: "#ea580c", name: "Orange", title: "橙色 / Orange" },
    { hex: "#dc2626", name: "Red", title: "红色 / Red" },
    { hex: "#db2777", name: "Magenta", title: "玫红 / Pink-Magenta" },
    { hex: "#7e22ce", name: "Violet", title: "蓝紫 / Violet-Purple" },
    { hex: "#78350f", name: "Brown", title: "棕色 / Brown" },
    { hex: "#1f2937", name: "Charcoal", title: "炭黑 / Charcoal-Black" },
  ];

  function resolveSpotColor(sp, theme) {
    const raw = (sp && sp.color ? String(sp.color).trim() : "");
    return /^#[0-9a-fA-F]{6}$/.test(raw) ? raw : theme.spotDefault;
  }

  let activePlateIdx = 0;
  let selectedSpotRef = null; // {laneIdx, spotIdx}

  function uid(prefix) {
    return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function defaultPlate(num) {
    return {
      id: uid("tlc"),
      title: `TLC Plate ${num}`,
      timepoint: "2 h",
      eluent: "PE : EA = 5 : 1",
      visualization: "UV254",
      notes: "",
      svg_filename: "",
      lanes: [
        { id: uid("ln"), label: "SM", spots: [{ id: uid("sp"), rf: 0.62, label: "SM", radius: 1.0, elongation: 1.0, intensity: 0.85, color: "", color_note: "", uv_active: true, stains: [] }] },
        { id: uid("ln"), label: "Co-spot", spots: [{ id: uid("sp"), rf: 0.62, label: "SM", radius: 1.0, elongation: 1.0, intensity: 0.70, color: "", color_note: "", uv_active: true, stains: [] }, { id: uid("sp"), rf: 0.38, label: "Prod", radius: 1.0, elongation: 1.0, intensity: 0.85, color: "", color_note: "", uv_active: true, stains: [] }] },
        { id: uid("ln"), label: "Rxn", spots: [{ id: uid("sp"), rf: 0.38, label: "Prod", radius: 1.0, elongation: 1.0, intensity: 0.90, color: "", color_note: "", uv_active: true, stains: [] }] },
      ],
    };
  }

  function escapeXml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function layoutMetrics(plate) {
    const nLanes = Math.max(1, (plate.lanes || []).length);
    const width = Math.max(320, 88 + nLanes * 72);
    const height = 344;
    const topY = 46;
    const botY = 282;
    const spanY = botY - topY;
    const padX = 48;
    const laneW = (width - padX * 2) / nLanes;
    return { nLanes, width, height, topY, botY, spanY, padX, laneW };
  }

  function buildPlateSvgString(plate, { forExport = false } = {}) {
    const theme = VIS_THEMES[plate.visualization] || VIS_THEMES.UV254;
    const { width, height, topY, botY, spanY, padX, laneW } = layoutMetrics(plate);

    const parts = [
      `<svg xmlns="http://www.w3.org/2000/svg" class="tlc-svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`,
      `<rect x="0" y="0" width="${width}" height="${height}" rx="6" fill="${theme.bg}" stroke="${theme.border}" stroke-width="2"/>`,
      `<text x="${width / 2}" y="20" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="700" fill="${theme.text}">${escapeXml(plate.title)}  (${escapeXml(plate.eluent)})</text>`,
      `<text x="${width / 2}" y="35" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="10" fill="${theme.text}" opacity="0.82">${escapeXml(theme.label)}${plate.timepoint ? " · " + escapeXml(plate.timepoint) : ""}</text>`,
      // Solvent front line (Rf = 1.0)
      `<line x1="34" y1="${topY}" x2="${width - 16}" y2="${topY}" stroke="${theme.line}" stroke-width="1.2" stroke-dasharray="5 3"/>`,
      `<text x="8" y="${topY + 4}" font-family="Consolas, monospace" font-size="9.5" fill="${theme.text}">1.0</text>`,
      // Reference Rf=0.5 tick
      `<line x1="34" y1="${(topY + botY) / 2}" x2="${width - 16}" y2="${(topY + botY) / 2}" stroke="${theme.line}" stroke-width="0.6" stroke-dasharray="2 4" opacity="0.5"/>`,
      `<text x="8" y="${(topY + botY) / 2 + 4}" font-family="Consolas, monospace" font-size="9.5" fill="${theme.text}" opacity="0.7">0.5</text>`,
      // Baseline (Rf = 0.0)
      `<line x1="34" y1="${botY}" x2="${width - 16}" y2="${botY}" stroke="${theme.line}" stroke-width="1.5"/>`,
      `<text x="8" y="${botY + 4}" font-family="Consolas, monospace" font-size="9.5" fill="${theme.text}">0.0</text>`,
    ];

    // Active crosshair guide line (editor only, hidden on export)
    let selInfo = null;
    if (!forExport && selectedSpotRef && plate.lanes[selectedSpotRef.laneIdx]?.spots[selectedSpotRef.spotIdx]) {
      const sp = plate.lanes[selectedSpotRef.laneIdx].spots[selectedSpotRef.spotIdx];
      const sy = botY - sp.rf * spanY;
      const cx = padX + laneW * (selectedSpotRef.laneIdx + 0.5);
      selInfo = { sp, sy, cx, rx: 10 * (sp.radius || 1.0), ry: 8.5 * (sp.radius || 1.0) * (sp.elongation || 1.0) };
      parts.push(
        `<g id="tlc-guide-group" pointer-events="none">`,
        `<line id="tlc-guide-line" x1="34" y1="${sy.toFixed(1)}" x2="${width - 12}" y2="${sy.toFixed(1)}" stroke="#0284c7" stroke-width="1.2" stroke-dasharray="4 3" opacity="0.88"/>`,
        `<rect id="tlc-guide-badge" x="2" y="${(sy - 8).toFixed(1)}" width="33" height="16" rx="3" fill="#0284c7"/>`,
        `<text id="tlc-guide-text" x="18.5" y="${(sy + 3.5).toFixed(1)}" text-anchor="middle" font-family="Consolas, monospace" font-size="9" font-weight="700" fill="#ffffff">${sp.rf.toFixed(2)}</text>`,
        `</g>`
      );
    }

    (plate.lanes || []).forEach((lane, lIdx) => {
      const cx = padX + laneW * (lIdx + 0.5);
      parts.push(`<line x1="${cx}" y1="${botY - 4}" x2="${cx}" y2="${botY + 4}" stroke="${theme.line}" stroke-width="1.4"/>`);
      parts.push(`<text x="${cx}" y="${botY + 22}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="700" fill="${theme.text}">${escapeXml(lane.label)}</text>`);
      parts.push(`<rect class="tlc-lane-hit" data-lane="${lIdx}" x="${padX + laneW * lIdx}" y="${topY}" width="${laneW}" height="${spanY}" fill="transparent"/>`);

      (lane.spots || []).forEach((sp, sIdx) => {
        const sy = botY - sp.rf * spanY;
        const rx = 10 * (sp.radius || 1.0);
        const ry = 8.5 * (sp.radius || 1.0) * (sp.elongation || 1.0);
        const fill = resolveSpotColor(sp, theme);
        const isSel = !forExport && selectedSpotRef && selectedSpotRef.laneIdx === lIdx && selectedSpotRef.spotIdx === sIdx;
        const op = clamp(sp.intensity ?? 0.85, 0.05, 1.0);
        const tipParts = [`Rf ${sp.rf.toFixed(2)}`];
        if (sp.label) tipParts.push(sp.label);
        if (sp.color_note) tipParts.push(sp.color_note);

        parts.push(
          `<ellipse class="tlc-spot" data-lane="${lIdx}" data-spot="${sIdx}" cx="${cx.toFixed(1)}" cy="${sy.toFixed(1)}" rx="${rx.toFixed(1)}" ry="${ry.toFixed(1)}" fill="${escapeXml(fill)}" opacity="${op.toFixed(2)}" style="cursor:ns-resize"><title>${escapeXml(tipParts.join(" · "))}</title></ellipse>`
        );
        if (isSel) {
          parts.push(
            `<ellipse id="tlc-halo-inner" pointer-events="none" cx="${cx.toFixed(1)}" cy="${sy.toFixed(1)}" rx="${(rx + 3).toFixed(1)}" ry="${(ry + 3).toFixed(1)}" fill="none" stroke="#ffffff" stroke-width="2.4" opacity="0.95"/>`,
            `<ellipse id="tlc-halo-outer" pointer-events="none" cx="${cx.toFixed(1)}" cy="${sy.toFixed(1)}" rx="${(rx + 5).toFixed(1)}" ry="${(ry + 5).toFixed(1)}" fill="none" stroke="#0284c7" stroke-width="2.2" stroke-dasharray="4 2"/>`
          );
        }
        parts.push(
          `<text class="tlc-rf-lbl" data-lane="${lIdx}" data-spot="${sIdx}" pointer-events="none" x="${(cx + rx + 6).toFixed(1)}" y="${(sy + 3).toFixed(1)}" font-family="Consolas, monospace" font-size="9" fill="${theme.text}" font-weight="${isSel ? "800" : "600"}">${sp.rf.toFixed(2)}</text>`
        );
      });
    });

    parts.push(`<text x="${width / 2}" y="${height - 10}" text-anchor="middle" font-family="Consolas, monospace" font-size="9" fill="${theme.text}" opacity="0.65">e-openote TLC Studio</text>`);
    parts.push(`</svg>`);
    return parts.join("\n");
  }

  function render(exp, callbacks) {
    const { onChange, onSaveSvg } = callbacks;
    const tabsEl = document.getElementById("tlc-tabs");
    const wsEl = document.getElementById("tlc-workspace");
    tabsEl.innerHTML = "";
    wsEl.innerHTML = "";

    const plates = exp.tlc_plates || [];
    if (!plates.length) {
      wsEl.innerHTML = `<div class="tlc-hint">No TLC plates yet. Click <strong>+ Add TLC Plate</strong> to draw one.</div>`;
      return;
    }
    if (activePlateIdx >= plates.length) activePlateIdx = 0;
    const plate = plates[activePlateIdx];
    const theme = VIS_THEMES[plate.visualization] || VIS_THEMES.UV254;
    const { topY, botY, spanY } = layoutMetrics(plate);

    // Validate selectedSpotRef
    if (selectedSpotRef && !plate.lanes[selectedSpotRef.laneIdx]?.spots[selectedSpotRef.spotIdx]) {
      selectedSpotRef = null;
    }

    plates.forEach((pl, idx) => {
      const btn = document.createElement("button");
      btn.className = `tlc-tab ${idx === activePlateIdx ? "active" : ""}`;
      btn.textContent = pl.title || `Plate ${idx + 1}`;
      btn.addEventListener("click", () => {
        activePlateIdx = idx;
        selectedSpotRef = null;
        render(exp, callbacks);
      });
      tabsEl.appendChild(btn);
    });

    const grid = document.createElement("div");
    grid.className = "tlc-grid";

    const plateBox = document.createElement("div");
    plateBox.className = "tlc-plate-box";
    plateBox.innerHTML = buildPlateSvgString(plate, { forExport: false }) +
      `<div class="tlc-hint">点击泳道空白处加点 · <strong>单击斑点选中</strong>（双环高亮）· <strong>上下拖拽</strong>平滑调整 R<sub>f</sub></div>`;

    const controls = document.createElement("div");
    controls.className = "tlc-controls";
    controls.innerHTML = `
      <div class="tlc-form-row">
        <label class="tlc-field">Title<input id="tlc-inp-title" type="text" value="${escapeXml(plate.title)}" /></label>
        <label class="tlc-field">Timepoint<input id="tlc-inp-time" type="text" value="${escapeXml(plate.timepoint)}" /></label>
        <label class="tlc-field">Eluent<input id="tlc-inp-eluent" type="text" value="${escapeXml(plate.eluent)}" /></label>
        <label class="tlc-field">Visualization
          <select id="tlc-inp-vis">
            ${Object.entries(VIS_THEMES).map(([k, v]) => `<option value="${k}" ${plate.visualization === k ? "selected" : ""}>${v.label}</option>`).join("")}
          </select>
        </label>
      </div>
      <div class="tlc-lanes-box">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <strong style="font-size:11.5px;color:#334155;">Lanes / 泳道</strong>
          <button id="tlc-add-lane" class="btn btn-outline btn-xs">+ Lane</button>
        </div>
        <div id="tlc-lanes-list"></div>
      </div>
      <div class="tlc-spots-picker">
        <strong style="font-size:11.5px;color:#334155;display:block;margin-bottom:5px;">Spots Quick-Picker / 斑点快选</strong>
        <div id="tlc-spots-pills" class="spots-pills"></div>
      </div>
      <div id="tlc-spot-inspector" class="tlc-inspector"></div>
      <div style="display:flex;gap:7px;flex-wrap:wrap;">
        <button id="tlc-save-svg" class="btn btn-primary btn-sm">Save TLC Snapshot (.svg)</button>
        <button id="tlc-download-svg" class="btn btn-outline btn-sm">Download SVG</button>
        <button id="tlc-del-plate" class="btn btn-danger-outline btn-sm">Delete Plate</button>
      </div>
    `;

    grid.appendChild(plateBox);
    grid.appendChild(controls);
    wsEl.appendChild(grid);

    // Build Spots Quick-Picker pills
    const pillsWrap = controls.querySelector("#tlc-spots-pills");
    let totalSpots = 0;
    plate.lanes.forEach((ln, lIdx) => {
      ln.spots.forEach((sp, sIdx) => {
        totalSpots++;
        const isSel = selectedSpotRef && selectedSpotRef.laneIdx === lIdx && selectedSpotRef.spotIdx === sIdx;
        const pct = Math.round(clamp(sp.intensity ?? 0.85, 0.05, 1) * 100);
        const dotColor = resolveSpotColor(sp, theme);
        const pillMeta = [sp.label, sp.color_note].filter(Boolean).join(" · ");
        const pill = document.createElement("button");
        pill.className = `spot-pill ${isSel ? "active" : ""}`;
        pill.innerHTML = `<span class="spot-dot" style="background:${escapeXml(dotColor)};opacity:${(pct / 100).toFixed(2)};"></span>` +
          `${escapeXml(ln.label)} · ${sp.rf.toFixed(2)}${pillMeta ? " (" + escapeXml(pillMeta) + ")" : ""} · ${pct}%`;
        pill.addEventListener("click", () => {
          selectedSpotRef = { laneIdx: lIdx, spotIdx: sIdx };
          render(exp, callbacks);
        });
        pillsWrap.appendChild(pill);
      });
    });
    if (!totalSpots) {
      pillsWrap.innerHTML = `<span class="tlc-hint">暂无斑点，点击左侧板面泳道添加。</span>`;
    }

    // Wire smooth SVG interactions (NO full render during mousemove!)
    const svgEl = plateBox.querySelector("svg");

    function svgPoint(ev) {
      const pt = svgEl.createSVGPoint();
      pt.x = ev.clientX;
      pt.y = ev.clientY;
      return pt.matrixTransform(svgEl.getScreenCTM().inverse());
    }

    svgEl.querySelectorAll(".tlc-spot").forEach((el) => {
      el.addEventListener("mousedown", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const lIdx = Number(el.dataset.lane);
        const sIdx = Number(el.dataset.spot);
        selectedSpotRef = { laneIdx: lIdx, spotIdx: sIdx };
        const startY = ev.clientY;
        let moved = false;

        const sp = plate.lanes[lIdx].spots[sIdx];
        const haloIn = svgEl.querySelector("#tlc-halo-inner");
        const haloOut = svgEl.querySelector("#tlc-halo-outer");
        const guideLine = svgEl.querySelector("#tlc-guide-line");
        const guideBadge = svgEl.querySelector("#tlc-guide-badge");
        const guideText = svgEl.querySelector("#tlc-guide-text");
        const rfLbl = svgEl.querySelector(`.tlc-rf-lbl[data-lane="${lIdx}"][data-spot="${sIdx}"]`);
        const rfInput = controls.querySelector("#sp-rf");

        function onMove(mEv) {
          if (Math.abs(mEv.clientY - startY) > 2) moved = true;
          if (!moved) return;
          const p = svgPoint(mEv);
          const rf = Math.round(clamp((botY - p.y) / spanY, 0, 1) * 100) / 100;
          sp.rf = rf;
          const sy = botY - rf * spanY;
          el.setAttribute("cy", sy.toFixed(1));
          if (haloIn) haloIn.setAttribute("cy", sy.toFixed(1));
          if (haloOut) haloOut.setAttribute("cy", sy.toFixed(1));
          if (guideLine) {
            guideLine.setAttribute("y1", sy.toFixed(1));
            guideLine.setAttribute("y2", sy.toFixed(1));
          }
          if (guideBadge) guideBadge.setAttribute("y", (sy - 8).toFixed(1));
          if (guideText) {
            guideText.setAttribute("y", (sy + 3.5).toFixed(1));
            guideText.textContent = rf.toFixed(2);
          }
          if (rfLbl) {
            rfLbl.setAttribute("y", (sy + 3).toFixed(1));
            rfLbl.textContent = rf.toFixed(2);
          }
          if (rfInput) rfInput.value = rf.toFixed(2);
        }

        function onUp() {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          if (moved) onChange();
          render(exp, callbacks);
        }

        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    });

    svgEl.querySelectorAll(".tlc-lane-hit").forEach((rect) => {
      rect.addEventListener("click", (ev) => {
        const p = svgPoint(ev);
        const lIdx = Number(rect.dataset.lane);
        const rf = Math.round(clamp((botY - p.y) / spanY, 0.02, 0.98) * 100) / 100;
        plate.lanes[lIdx].spots.push({
          id: uid("sp"),
          rf,
          label: "",
          radius: 1.0,
          elongation: 1.0,
          intensity: 0.85,
          color: "",
          color_note: "",
          uv_active: true,
          stains: [],
        });
        selectedSpotRef = { laneIdx: lIdx, spotIdx: plate.lanes[lIdx].spots.length - 1 };
        onChange();
        render(exp, callbacks);
      });
    });

    // Metadata bindings
    controls.querySelector("#tlc-inp-title").addEventListener("input", (e) => { plate.title = e.target.value; onChange(); });
    controls.querySelector("#tlc-inp-time").addEventListener("input", (e) => { plate.timepoint = e.target.value; onChange(); });
    controls.querySelector("#tlc-inp-eluent").addEventListener("input", (e) => { plate.eluent = e.target.value; onChange(); });
    controls.querySelector("#tlc-inp-vis").addEventListener("change", (e) => {
      const prevTheme = VIS_THEMES[plate.visualization];
      plate.visualization = e.target.value;
      if (prevTheme) {
        (plate.lanes || []).forEach((ln) => {
          (ln.spots || []).forEach((sp) => {
            if (sp.color && sp.color.toLowerCase() === prevTheme.spotDefault.toLowerCase()) {
              sp.color = "";
            }
          });
        });
      }
      onChange();
      render(exp, callbacks);
    });

    // Lanes list
    const lanesList = controls.querySelector("#tlc-lanes-list");
    plate.lanes.forEach((ln, lIdx) => {
      const chip = document.createElement("span");
      chip.className = "tlc-lane-chip";
      chip.innerHTML = `<input type="text" value="${escapeXml(ln.label)}" /><button class="row-del" title="Remove lane">&times;</button>`;
      chip.querySelector("input").addEventListener("change", (e) => { ln.label = e.target.value; onChange(); render(exp, callbacks); });
      chip.querySelector("button").addEventListener("click", () => {
        if (plate.lanes.length <= 1) return;
        plate.lanes.splice(lIdx, 1);
        selectedSpotRef = null;
        onChange();
        render(exp, callbacks);
      });
      lanesList.appendChild(chip);
    });

    controls.querySelector("#tlc-add-lane").addEventListener("click", () => {
      plate.lanes.push({ id: uid("ln"), label: `F${plate.lanes.length + 1}`, spots: [] });
      onChange();
      render(exp, callbacks);
    });

    // Spot Inspector with explicit numeric controls & intensity presets
    const insp = controls.querySelector("#tlc-spot-inspector");
    if (selectedSpotRef && plate.lanes[selectedSpotRef.laneIdx]?.spots[selectedSpotRef.spotIdx]) {
      const laneLabel = plate.lanes[selectedSpotRef.laneIdx].label;
      const sp = plate.lanes[selectedSpotRef.laneIdx].spots[selectedSpotRef.spotIdx];
      const rad = Number(sp.radius ?? 1.0);
      const elong = Number(sp.elongation ?? 1.0);
      const intPct = Math.round(clamp(sp.intensity ?? 0.85, 0.1, 1.0) * 100);
      const currentColor = resolveSpotColor(sp, theme);
      const rawColor = (sp.color || "").trim().toLowerCase();

      insp.innerHTML = `
        <div class="insp-head">
          <strong style="font-size:12px;color:#0f2942;">Selected Spot: <span class="badge-lane">${escapeXml(laneLabel)}</span></strong>
          <div style="display:flex;gap:5px;">
            <button id="sp-sync-rf" class="btn btn-outline btn-xs" title="将当前点的大小、拖尾、颜色与颜色描述同步给所有相近 Rf (±0.02) 的斑点（保留各自浓淡）">同 R<sub>f</sub> 统一外观</button>
            <button id="sp-del" class="btn btn-danger-outline btn-xs">Delete Spot</button>
          </div>
        </div>
        <div class="tlc-form-row" style="margin-bottom:8px;">
          <label class="tlc-field">R<sub>f</sub> (0.00–1.00)<input id="sp-rf" type="number" step="0.01" min="0" max="1" value="${sp.rf.toFixed(2)}" /></label>
          <label class="tlc-field">Label / 备注<input id="sp-lbl" type="text" value="${escapeXml(sp.label)}" placeholder="SM / Prod / trace..." /></label>
          <label class="tlc-field">Color Note / 颜色描述<input id="sp-color-note" type="text" value="${escapeXml(sp.color_note || "")}" placeholder="如：蓝紫、玫红、浅黄、加热变深蓝..." /></label>
        </div>

        <div class="spot-color-bar">
          <span class="preset-lbl">Color / 斑点颜色:</span>
          ${SPOT_COLOR_PRESETS.map((c) => {
            const isActive = c.hex === "" ? !rawColor : rawColor === c.hex.toLowerCase();
            if (c.hex === "") {
              return `<button type="button" class="color-swatch color-swatch-auto ${isActive ? "active" : ""}" data-hex="" title="${escapeXml(c.title)}">Auto</button>`;
            }
            return `<button type="button" class="color-swatch ${isActive ? "active" : ""}" data-hex="${c.hex}" style="background:${c.hex};" title="${escapeXml(c.title)}"></button>`;
          }).join("")}
          <input id="sp-color-picker" class="spot-color-picker" type="color" value="${escapeXml(currentColor)}" title="自定义颜色 / Custom color" />
        </div>

        <div class="tlc-slider-grid">
          <div class="slider-row">
            <span class="slider-lbl">Size 大小</span>
            <input id="sp-size-r" type="range" min="0.40" max="2.50" step="0.05" value="${rad.toFixed(2)}" />
            <input id="sp-size-n" type="number" min="0.40" max="2.50" step="0.05" value="${rad.toFixed(2)}" />
          </div>
          <div class="slider-row">
            <span class="slider-lbl">Tailing 拖尾</span>
            <input id="sp-tail-r" type="range" min="0.60" max="3.00" step="0.05" value="${elong.toFixed(2)}" />
            <input id="sp-tail-n" type="number" min="0.60" max="3.00" step="0.05" value="${elong.toFixed(2)}" />
          </div>
          <div class="slider-row">
            <span class="slider-lbl">Intensity 浓淡</span>
            <input id="sp-int-r" type="range" min="10" max="100" step="5" value="${intPct}" />
            <span class="num-unit"><input id="sp-int-n" type="number" min="10" max="100" step="5" value="${intPct}" />%</span>
          </div>
        </div>

        <div class="intensity-presets">
          <span class="preset-lbl">浓淡快捷档:</span>
          <button type="button" class="btn btn-outline btn-xs int-preset" data-val="25">极淡 25%</button>
          <button type="button" class="btn btn-outline btn-xs int-preset" data-val="50">较淡 50%</button>
          <button type="button" class="btn btn-outline btn-xs int-preset" data-val="80">正常 80%</button>
          <button type="button" class="btn btn-outline btn-xs int-preset" data-val="100">很浓 100%</button>
        </div>
      `;

      insp.querySelector("#sp-rf").addEventListener("change", (e) => {
        sp.rf = Math.round(clamp(Number(e.target.value) || 0, 0, 1) * 100) / 100;
        onChange();
        render(exp, callbacks);
      });
      insp.querySelector("#sp-lbl").addEventListener("input", (e) => {
        sp.label = e.target.value;
        onChange();
      });
      insp.querySelector("#sp-color-note").addEventListener("input", (e) => {
        sp.color_note = e.target.value;
        onChange();
      });

      insp.querySelectorAll(".color-swatch").forEach((btn) => {
        btn.addEventListener("click", () => {
          sp.color = btn.dataset.hex;
          onChange();
          render(exp, callbacks);
        });
      });

      const colorPicker = insp.querySelector("#sp-color-picker");
      colorPicker.addEventListener("input", (e) => {
        sp.color = e.target.value;
        const spotEl = svgEl.querySelector(`.tlc-spot[data-lane="${selectedSpotRef.laneIdx}"][data-spot="${selectedSpotRef.spotIdx}"]`);
        if (spotEl) spotEl.setAttribute("fill", sp.color);
      });
      colorPicker.addEventListener("change", () => {
        onChange();
        render(exp, callbacks);
      });

      function updateSelectedSpotDom() {
        const lIdx = selectedSpotRef.laneIdx;
        const sIdx = selectedSpotRef.spotIdx;
        const spotEl = svgEl.querySelector(`.tlc-spot[data-lane="${lIdx}"][data-spot="${sIdx}"]`);
        const haloIn = svgEl.querySelector("#tlc-halo-inner");
        const haloOut = svgEl.querySelector("#tlc-halo-outer");
        const rfLbl = svgEl.querySelector(`.tlc-rf-lbl[data-lane="${lIdx}"][data-spot="${sIdx}"]`);
        const rx = 10 * (sp.radius || 1.0);
        const ry = 8.5 * (sp.radius || 1.0) * (sp.elongation || 1.0);
        const op = clamp(sp.intensity ?? 0.85, 0.05, 1.0);
        if (spotEl) {
          spotEl.setAttribute("rx", rx.toFixed(1));
          spotEl.setAttribute("ry", ry.toFixed(1));
          spotEl.setAttribute("opacity", op.toFixed(2));
        }
        if (haloIn) {
          haloIn.setAttribute("rx", (rx + 3).toFixed(1));
          haloIn.setAttribute("ry", (ry + 3).toFixed(1));
        }
        if (haloOut) {
          haloOut.setAttribute("rx", (rx + 5).toFixed(1));
          haloOut.setAttribute("ry", (ry + 5).toFixed(1));
        }
        if (rfLbl && spotEl) {
          const cx = Number(spotEl.getAttribute("cx")) || 0;
          rfLbl.setAttribute("x", (cx + rx + 6).toFixed(1));
        }
      }

      function bindPair(rangeSel, numSel, onVal) {
        const rEl = insp.querySelector(rangeSel);
        const nEl = insp.querySelector(numSel);
        const isInt = rangeSel.includes("int");
        rEl.addEventListener("input", () => {
          const v = Number(rEl.value);
          nEl.value = isInt ? String(Math.round(v)) : v.toFixed(2);
          onVal(v);
          updateSelectedSpotDom();
        });
        rEl.addEventListener("change", () => {
          onChange();
          render(exp, callbacks);
        });
        nEl.addEventListener("change", () => {
          const v = clamp(Number(nEl.value) || 0, Number(nEl.min), Number(nEl.max));
          rEl.value = String(v);
          nEl.value = isInt ? String(Math.round(v)) : v.toFixed(2);
          onVal(v);
          onChange();
          render(exp, callbacks);
        });
      }

      bindPair("#sp-size-r", "#sp-size-n", (v) => { sp.radius = Math.round(v * 100) / 100; });
      bindPair("#sp-tail-r", "#sp-tail-n", (v) => { sp.elongation = Math.round(v * 100) / 100; });
      bindPair("#sp-int-r", "#sp-int-n", (v) => { sp.intensity = Math.round(v) / 100; });

      insp.querySelectorAll(".int-preset").forEach((btn) => {
        btn.addEventListener("click", () => {
          sp.intensity = Number(btn.dataset.val) / 100;
          onChange();
          render(exp, callbacks);
        });
      });

      insp.querySelector("#sp-sync-rf").addEventListener("click", () => {
        let count = 0;
        plate.lanes.forEach((ln) => {
          ln.spots.forEach((other) => {
            if (other !== sp && Math.abs(other.rf - sp.rf) <= 0.02) {
              other.radius = sp.radius;
              other.elongation = sp.elongation;
              other.color = sp.color || "";
              other.color_note = sp.color_note || "";
              count++;
            }
          });
        });
        onChange();
        render(exp, callbacks);
        window.showToast(count > 0 ? `已同步 ${count} 个相近 Rf 斑点的大小、拖尾、颜色与颜色描述（保留各自浓淡）` : "没有找到其他 Rf 相近 (±0.02) 的斑点");
      });

      insp.querySelector("#sp-del").addEventListener("click", () => {
        plate.lanes[selectedSpotRef.laneIdx].spots.splice(selectedSpotRef.spotIdx, 1);
        selectedSpotRef = null;
        onChange();
        render(exp, callbacks);
      });
    } else {
      insp.innerHTML = `<div class="tlc-hint">请<strong>单击左侧板面上的斑点</strong>，或在上方<strong>斑点快选条</strong>中选择一个点，即可精确调整 R<sub>f</sub>、大小、拖尾和浓淡。</div>`;
    }

    // Export clean SVG (without selection halo or guide line!)
    controls.querySelector("#tlc-save-svg").addEventListener("click", () => {
      onSaveSvg(plate.id, buildPlateSvgString(plate, { forExport: true }));
    });
    controls.querySelector("#tlc-download-svg").addEventListener("click", () => {
      const blob = new Blob([buildPlateSvgString(plate, { forExport: true })], { type: "image/svg+xml" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${exp.id}_${plate.title.replace(/[^A-Za-z0-9_-]/g, "_")}.svg`;
      a.click();
    });
    controls.querySelector("#tlc-del-plate").addEventListener("click", () => {
      exp.tlc_plates.splice(activePlateIdx, 1);
      activePlateIdx = Math.max(0, activePlateIdx - 1);
      selectedSpotRef = null;
      onChange();
      render(exp, callbacks);
    });
  }

  return { render, defaultPlate };
})();
