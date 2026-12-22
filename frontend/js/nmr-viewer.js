/* Interactive 1D NMR Spectrum Viewer + Attachments Gallery */
window.NMRViewer = (() => {
  function formatSize(bytes) {
    if (!bytes) return "0 KB";
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderInteractiveSpectrum(container, data) {
    const metaInfo = [
      data.nucleus || "1H",
      data.frequency_mhz ? `${data.frequency_mhz} MHz` : "",
      data.solvent || "",
      `${data.point_count} pts`,
    ].filter(Boolean).join(" · ");

    container.innerHTML = `
      <div class="preview-header">
        <div>
          <strong>${escapeHtml(data.title || data.original_name)}</strong>
          <div style="font-size:11px;color:#64748b;">${escapeHtml(metaInfo)} · Wheel: Zoom · Drag: Pan · Shift+Drag: Integrate region</div>
        </div>
        <div class="nmr-toolbar">
          <label>Peak Threshold: <input id="nmr-thresh" type="range" min="2" max="60" value="8" style="width:80px;vertical-align:middle;" /> <span id="nmr-thresh-val">8%</span></label>
          <button id="nmr-clear-int" class="btn btn-outline btn-xs">Clear Integrals</button>
          <button id="nmr-reset" class="btn btn-outline btn-xs">Reset Zoom</button>
          <button id="nmr-copy-peaks" class="btn btn-primary btn-xs">Copy Peak List</button>
        </div>
      </div>
      <canvas id="nmr-canvas" class="nmr-canvas" width="980" height="310"></canvas>
      <div id="nmr-peak-list" class="peak-list-box"></div>
    `;

    const canvas = container.querySelector("#nmr-canvas");
    const ctx = canvas.getContext("2d");
    const threshSlider = container.querySelector("#nmr-thresh");
    const threshVal = container.querySelector("#nmr-thresh-val");
    const peakListEl = container.querySelector("#nmr-peak-list");

    const ppm = data.ppm;
    const inten = data.intensity;
    const fullMax = ppm[0]; // descending ppm
    const fullMin = ppm[ppm.length - 1];

    let viewMax = fullMax;
    let viewMin = fullMin;
    let peakThreshold = 8;
    let integrals = []; // {from, to, area}

    const pad = { l: 46, r: 18, t: 28, b: 36 };
    const plotW = canvas.width - pad.l - pad.r;
    const plotH = canvas.height - pad.t - pad.b;

    function ppmToX(p) {
      return pad.l + ((viewMax - p) / (viewMax - viewMin || 1)) * plotW;
    }
    function xToPpm(x) {
      return viewMax - ((x - pad.l) / plotW) * (viewMax - viewMin);
    }
    function yToPx(y) {
      return pad.t + plotH - (y / 108) * plotH;
    }

    function computeArea(p1, p2) {
      const hi = Math.max(p1, p2);
      const lo = Math.min(p1, p2);
      let area = 0;
      for (let i = 0; i < ppm.length - 1; i++) {
        const a = ppm[i], b = ppm[i + 1];
        if (a <= hi && b >= lo) {
          const dx = Math.abs(a - b);
          area += 0.5 * (Math.max(0, inten[i]) + Math.max(0, inten[i + 1])) * dx;
        }
      }
      return area;
    }

    function visiblePeaks() {
      const filtered = [];
      for (let i = 1; i < inten.length - 1; i++) {
        if (ppm[i] > viewMax || ppm[i] < viewMin) continue;
        const y = inten[i];
        if (y >= peakThreshold && y >= inten[i - 1] && y > inten[i + 1]) {
          if (!filtered.length || Math.abs(filtered[filtered.length - 1].ppm - ppm[i]) > (viewMax - viewMin) * 0.006) {
            filtered.push({ ppm: ppm[i], intensity: y });
          } else if (y > filtered[filtered.length - 1].intensity) {
            filtered[filtered.length - 1] = { ppm: ppm[i], intensity: y };
          }
        }
      }
      return filtered;
    }

    let selStartPpm = null;
    let selCurPpm = null;

    function draw() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      // Grid lines
      ctx.strokeStyle = "#f1f5f9";
      ctx.lineWidth = 1;
      const span = viewMax - viewMin;
      const rawStep = span / 10;
      const mag = Math.pow(10, Math.floor(Math.log10(rawStep || 1)));
      const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => span / s <= 12) || mag;
      const firstTick = Math.ceil(viewMin / step) * step;

      ctx.font = "11px Consolas, monospace";
      ctx.fillStyle = "#475569";
      ctx.textAlign = "center";

      for (let t = firstTick; t <= viewMax; t += step) {
        const x = ppmToX(t);
        ctx.beginPath();
        ctx.moveTo(x, pad.t);
        ctx.lineTo(x, pad.t + plotH);
        ctx.stroke();
        ctx.fillText(t.toFixed(step < 0.1 ? 2 : 1), x, pad.t + plotH + 16);
      }
      ctx.fillText("δ (ppm)", pad.l + plotW / 2, canvas.height - 5);

      // Axes frame
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 1.2;
      ctx.strokeRect(pad.l, pad.t, plotW, plotH);

      // Baseline
      const baseY = yToPx(0);
      ctx.strokeStyle = "#cbd5e1";
      ctx.beginPath();
      ctx.moveTo(pad.l, baseY);
      ctx.lineTo(pad.l + plotW, baseY);
      ctx.stroke();

      // Integrals highlight
      const refArea = integrals.length ? integrals[0].area || 1 : 1;
      integrals.forEach((rg) => {
        const x1 = ppmToX(Math.max(rg.from, rg.to));
        const x2 = ppmToX(Math.min(rg.from, rg.to));
        ctx.fillStyle = "rgba(16, 185, 129, 0.12)";
        ctx.fillRect(x1, pad.t, x2 - x1, plotH);
        ctx.strokeStyle = "#059669";
        ctx.lineWidth = 1.2;
        ctx.strokeRect(x1, pad.t, x2 - x1, plotH);
        const rel = rg.area / refArea;
        ctx.fillStyle = "#065f46";
        ctx.font = "bold 11px Consolas, monospace";
        ctx.fillText(`${rel.toFixed(2)} H`, (x1 + x2) / 2, pad.t + plotH - 8);
      });

      // Active Shift+drag selection
      if (selStartPpm !== null && selCurPpm !== null) {
        const x1 = ppmToX(Math.max(selStartPpm, selCurPpm));
        const x2 = ppmToX(Math.min(selStartPpm, selCurPpm));
        ctx.fillStyle = "rgba(2, 132, 199, 0.14)";
        ctx.fillRect(x1, pad.t, x2 - x1, plotH);
      }

      // Spectrum curve
      ctx.save();
      ctx.beginPath();
      ctx.rect(pad.l, pad.t, plotW, plotH);
      ctx.clip();
      ctx.strokeStyle = "#0f2942";
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      let started = false;
      for (let i = 0; i < ppm.length; i++) {
        if (ppm[i] > viewMax + span * 0.05 || ppm[i] < viewMin - span * 0.05) continue;
        const x = ppmToX(ppm[i]);
        const y = yToPx(inten[i]);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();

      // Peak labels
      const pks = visiblePeaks();
      ctx.fillStyle = "#b91c1c";
      ctx.font = "10px Consolas, monospace";
      pks.slice(0, 45).forEach((pk) => {
        const x = ppmToX(pk.ppm);
        const y = yToPx(pk.intensity);
        ctx.beginPath();
        ctx.moveTo(x, y - 2);
        ctx.lineTo(x, y - 8);
        ctx.strokeStyle = "#dc2626";
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.fillText(pk.ppm.toFixed(2), x, Math.max(12, y - 11));
      });

      peakListEl.textContent = pks.length
        ? `${data.nucleus || "1H"} NMR (${data.frequency_mhz || "?"} MHz, ${data.solvent || "solvent"}) δ ` +
          pks.map((p) => p.ppm.toFixed(2)).join(", ") + " ppm."
        : "No peaks above threshold in current view.";
    }

    let isPanning = false;
    let panStartX = 0;
    let panViewMax = 0;
    let panViewMin = 0;

    function canvasX(ev) {
      const rect = canvas.getBoundingClientRect();
      return ((ev.clientX - rect.left) / rect.width) * canvas.width;
    }

    canvas.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const x = canvasX(ev);
      const focusPpm = xToPpm(x);
      const factor = ev.deltaY < 0 ? 0.78 : 1.28;
      const newSpan = Math.max(0.15, Math.min(fullMax - fullMin, (viewMax - viewMin) * factor));
      const frac = (x - pad.l) / plotW;
      viewMax = focusPpm + frac * newSpan;
      viewMin = viewMax - newSpan;
      if (viewMax > fullMax + 0.5) { viewMax = fullMax + 0.5; viewMin = viewMax - newSpan; }
      if (viewMin < fullMin - 0.5) { viewMin = fullMin - 0.5; viewMax = viewMin + newSpan; }
      draw();
    }, { passive: false });

    canvas.addEventListener("mousedown", (ev) => {
      const x = canvasX(ev);
      if (ev.shiftKey) {
        selStartPpm = xToPpm(x);
        selCurPpm = selStartPpm;
      } else {
        isPanning = true;
        panStartX = x;
        panViewMax = viewMax;
        panViewMin = viewMin;
      }
    });

    canvas.addEventListener("mousemove", (ev) => {
      const x = canvasX(ev);
      if (selStartPpm !== null) {
        selCurPpm = xToPpm(x);
        draw();
      } else if (isPanning) {
        const dx = x - panStartX;
        const deltaPpm = (dx / plotW) * (panViewMax - panViewMin);
        viewMax = panViewMax + deltaPpm;
        viewMin = panViewMin + deltaPpm;
        draw();
      }
    });

    window.addEventListener("mouseup", () => {
      if (selStartPpm !== null && selCurPpm !== null && Math.abs(selCurPpm - selStartPpm) > 0.02) {
        const area = computeArea(selStartPpm, selCurPpm);
        integrals.push({ from: selStartPpm, to: selCurPpm, area });
      }
      selStartPpm = null;
      selCurPpm = null;
      isPanning = false;
      draw();
    });

    threshSlider.addEventListener("input", () => {
      peakThreshold = Number(threshSlider.value);
      threshVal.textContent = `${peakThreshold}%`;
      draw();
    });
    container.querySelector("#nmr-clear-int").addEventListener("click", () => { integrals = []; draw(); });
    container.querySelector("#nmr-reset").addEventListener("click", () => { viewMax = fullMax; viewMin = fullMin; draw(); });
    container.querySelector("#nmr-copy-peaks").addEventListener("click", () => {
      navigator.clipboard.writeText(peakListEl.textContent).catch(() => {});
      window.showToast("NMR peak list copied.");
    });

    draw();
  }

  function renderAttachments(exp, callbacks) {
    const { onDeleted } = callbacks;
    const listEl = document.getElementById("att-list");
    const previewEl = document.getElementById("preview-panel");
    listEl.innerHTML = "";
    previewEl.classList.add("hidden");

    const atts = exp.attachments || [];
    if (!atts.length) {
      listEl.innerHTML = `<div class="tlc-hint">No analytical files attached yet. Drag and drop spectra (.csv, .txt, .jdx), PDFs, images, or .mnova archives above.</div>`;
      return;
    }

    atts.forEach((a) => {
      const row = document.createElement("div");
      row.className = "att-item";
      const fileUrl = `/api/experiments/${encodeURIComponent(exp.id)}/attachments/${encodeURIComponent(a.id)}/file`;
      const isPdf = a.original_name.toLowerCase().endsWith(".pdf");
      const isImg = /\.(png|jpe?g|gif|webp|svg)$/i.test(a.original_name);

      row.innerHTML = `
        <div class="att-info">
          <span class="att-cat">${escapeHtml(a.category)}</span>
          <div style="min-width:0;">
            <div class="att-name">${escapeHtml(a.original_name)}</div>
            <div class="att-size">${formatSize(a.size_bytes)}${a.notes ? " · " + escapeHtml(a.notes) : ""}</div>
          </div>
        </div>
        <div class="att-actions">
          ${(a.nmr_previewable || isPdf || isImg) ? `<button class="btn btn-primary btn-xs btn-preview">Preview</button>` : ""}
          <button class="btn btn-outline btn-xs btn-open-local" title="Open with default local app (e.g. MestReNova)">Open Local</button>
          <a href="${fileUrl}?download=true" class="btn btn-outline btn-xs" download>Download</a>
          <button class="btn btn-danger-outline btn-xs btn-del">&times;</button>
        </div>
      `;

      const prevBtn = row.querySelector(".btn-preview");
      if (prevBtn) {
        prevBtn.addEventListener("click", async () => {
          previewEl.classList.remove("hidden");
          previewEl.innerHTML = `<div class="tlc-hint">Loading preview...</div>`;
          try {
            if (a.nmr_previewable) {
              const nmrData = await EOpenoteAPI.getAttachmentNmr(exp.id, a.id);
              renderInteractiveSpectrum(previewEl, nmrData);
            } else if (isPdf) {
              previewEl.innerHTML = `<div class="preview-header"><strong>${escapeHtml(a.original_name)}</strong></div><iframe src="${fileUrl}" style="width:100%;height:520px;border:1px solid #cbd5e1;border-radius:6px;"></iframe>`;
            } else if (isImg) {
              previewEl.innerHTML = `<div class="preview-header"><strong>${escapeHtml(a.original_name)}</strong></div><img src="${fileUrl}" style="max-width:100%;max-height:480px;border-radius:6px;display:block;margin:0 auto;" />`;
            }
          } catch (err) {
            previewEl.innerHTML = `<div class="warnings-banner">Preview failed: ${escapeHtml(err.message)}</div>`;
          }
        });
      }

      row.querySelector(".btn-open-local").addEventListener("click", async () => {
        try {
          await EOpenoteAPI.openAttachmentLocal(exp.id, a.id);
          window.showToast(`Launched ${a.original_name} locally.`);
        } catch (err) {
          window.showToast(`Could not open locally: ${err.message}`);
        }
      });

      row.querySelector(".btn-del").addEventListener("click", async () => {
        if (!confirm(`Delete attachment "${a.original_name}"?`)) return;
        await EOpenoteAPI.deleteAttachment(exp.id, a.id);
        onDeleted();
      });

      listEl.appendChild(row);
    });
  }

  return { renderAttachments };
})();
