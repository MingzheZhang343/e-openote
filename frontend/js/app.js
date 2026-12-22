/* Main application controller for e-openote */
(() => {
  let experiments = [];
  let activeExp = null;
  let statusFilter = "";
  let searchQuery = "";
  let isDirty = false;
  let toastTimer = null;
  let recalcSeq = 0;

  function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
  }
  window.showToast = showToast;

  function setDirty(flag) {
    isDirty = flag;
    const ind = document.getElementById("save-indicator");
    if (flag) {
      ind.textContent = "Unsaved changes";
      ind.classList.add("dirty");
    } else {
      ind.textContent = "Saved";
      ind.classList.remove("dirty");
    }
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderSidebar() {
    const listEl = document.getElementById("exp-list");
    listEl.innerHTML = "";
    const q = searchQuery.trim().toLowerCase();

    const filtered = experiments.filter((e) => {
      if (statusFilter && e.status !== statusFilter) return false;
      if (!q) return true;
      const hay = [
        e.id, e.title, e.project, (e.tags || []).join(" "),
        ...(e.reagents || []).map((r) => `${r.name} ${r.smiles}`),
        ...(e.products || []).map((p) => `${p.name} ${p.smiles}`),
      ].join(" ").toLowerCase();
      return hay.includes(q);
    });

    if (!filtered.length) {
      listEl.innerHTML = `<div style="font-size:11.5px;color:#94a3b8;padding:10px;">No matching experiments.</div>`;
      return;
    }

    filtered.forEach((e) => {
      const card = document.createElement("div");
      card.className = `exp-card ${activeExp && activeExp.id === e.id ? "active" : ""}`;
      const prod = e.products && e.products[0];
      let yieldChip = "";
      if (prod && prod.isolated_yield_pct != null) {
        const y = prod.isolated_yield_pct;
        const cls = y > 105 ? "yield-bad" : y >= 80 ? "yield-good" : y >= 50 ? "yield-mid" : "yield-bad";
        yieldChip = `<span class="yield-chip ${cls}">${y.toFixed(0)}%</span>`;
      }
      card.innerHTML = `
        <div class="exp-card-top">
          <span class="exp-card-id">${escapeHtml(e.id)}</span>
          <span class="status-dot status-${escapeHtml(e.status)}" title="${escapeHtml(e.status)}"></span>
        </div>
        <div class="exp-card-title">${escapeHtml(e.title || "Untitled Reaction")}</div>
        <div class="exp-card-meta">
          <span>${escapeHtml(e.reaction_date || "")}</span>
          ${yieldChip}
        </div>
      `;
      card.addEventListener("click", () => selectExperiment(e.id));
      listEl.appendChild(card);
    });
  }

  async function refreshReactionScheme() {
    if (!activeExp) return;
    const box = document.getElementById("reaction-scheme-container");
    const reactantSmiles = (activeExp.reagents || [])
      .filter((r) => (r.role === "reactant" || r.is_limiting) && r.smiles)
      .map((r) => r.smiles);
    const productSmiles = (activeExp.products || []).filter((p) => p.smiles).map((p) => p.smiles);
    const topParts = (activeExp.reagents || [])
      .filter((r) => !r.is_limiting && r.role !== "reactant" && r.name)
      .map((r) => r.equiv != null ? `${r.name} (${r.equiv.toFixed(r.equiv < 0.2 ? 2 : 1)} eq)` : r.name);
    const solvStr = (activeExp.solvents || []).filter((s) => s.name).map((s) => s.name).join(" / ");
    const botParts = [solvStr, activeExp.temperature, activeExp.duration, activeExp.atmosphere].filter(Boolean);

    try {
      const svg = await EOpenoteAPI.reactionSvg({
        reagent_smiles: reactantSmiles,
        product_smiles: productSmiles,
        top_text: topParts.slice(0, 3).join(", "),
        bottom_text: botParts.join(", "),
      });
      box.innerHTML = svg;
    } catch (err) {
      box.innerHTML = `<div class="tlc-hint">Scheme error: ${escapeHtml(err.message)}</div>`;
    }
  }

  function bindHeaderAndNotebook() {
    const map = [
      ["exp-title", "title"],
      ["exp-project", "project"],
      ["exp-date", "reaction_date"],
      ["exp-status", "status"],
      ["exp-temp", "temperature"],
      ["exp-duration", "duration"],
      ["exp-atm", "atmosphere"],
      ["exp-procedure", "procedure"],
      ["exp-workup", "workup"],
      ["exp-observations", "observations"],
      ["exp-conclusion", "conclusion"],
    ];
    map.forEach(([elId, field]) => {
      document.getElementById(elId).addEventListener("input", (e) => {
        if (!activeExp) return;
        activeExp[field] = e.target.value;
        setDirty(true);
      });
    });
    document.getElementById("exp-tags").addEventListener("input", (e) => {
      if (!activeExp) return;
      activeExp.tags = e.target.value.split(",").map((t) => t.trim()).filter(Boolean);
      setDirty(true);
    });
  }

  function renderActiveExperiment() {
    const emptyEl = document.getElementById("empty-state");
    const viewEl = document.getElementById("exp-view");
    if (!activeExp) {
      emptyEl.classList.remove("hidden");
      viewEl.classList.add("hidden");
      return;
    }
    emptyEl.classList.add("hidden");
    viewEl.classList.remove("hidden");

    document.getElementById("exp-id-badge").textContent = activeExp.id;
    document.getElementById("exp-title").value = activeExp.title || "";
    document.getElementById("exp-project").value = activeExp.project || "General";
    document.getElementById("exp-date").value = activeExp.reaction_date || "";
    document.getElementById("exp-status").value = activeExp.status || "planned";
    document.getElementById("exp-temp").value = activeExp.temperature || "";
    document.getElementById("exp-duration").value = activeExp.duration || "";
    document.getElementById("exp-atm").value = activeExp.atmosphere || "";
    document.getElementById("exp-tags").value = (activeExp.tags || []).join(", ");
    document.getElementById("exp-procedure").value = activeExp.procedure || "";
    document.getElementById("exp-workup").value = activeExp.workup || "";
    document.getElementById("exp-observations").value = activeExp.observations || "";
    document.getElementById("exp-conclusion").value = activeExp.conclusion || "";

    renderStoich();
    refreshReactionScheme();
    renderTLC();
    renderAtts();
  }

  function renderStoich() {
    if (!activeExp) return;
    StoichUI.render(activeExp, {
      onChange: () => setDirty(true),
      onInvalidate: () => {
        recalcSeq++;
      },
      onRecalc: async (opts = false) => {
        if (!activeExp) return;
        const inPlace = typeof opts === "object" && opts !== null && Boolean(opts.inPlace);
        const refreshScheme = typeof opts === "boolean" ? opts : Boolean(opts && opts.refreshScheme);
        const seq = ++recalcSeq;
        const calc = await EOpenoteAPI.recalculate(activeExp);
        if (seq !== recalcSeq) return;
        activeExp = calc;
        if (inPlace) {
          if (!StoichUI.syncValues(activeExp)) renderStoich();
        } else {
          renderStoich();
        }
        if (refreshScheme) refreshReactionScheme();
      },
      onOpenSketcher: (kind, idx) => {
        const list = kind === "reagent" ? activeExp.reagents : activeExp.products;
        const row = list[idx];
        MolEditor.open({
          title: `Edit ${kind === "reagent" ? "Reagent" : "Product"}: ${row.name || "Structure"}`,
          name: row.name || "",
          smiles: row.smiles || "",
          molblock: row.molblock || "",
          formula: row.formula || "",
          mw: row.mw,
          onApply: async (parsed) => {
            if (parsed.display_name && (!row.name || parsed.source === "library" || parsed.is_formula_only)) {
              row.name = parsed.display_name;
            }
            row.smiles = parsed.canonical_smiles || "";
            row.molblock = parsed.molblock || "";
            row.formula = parsed.formula || "";
            if (parsed.mw != null) row.mw = parsed.mw;
            if (parsed.exact_mass != null) row.exact_mass = parsed.exact_mass;
            if (kind === "reagent") {
              if (parsed.role && !row.is_limiting) row.role = parsed.role;
              if (parsed.density_g_ml != null) row.density_g_ml = parsed.density_g_ml;
              if (parsed.molarity_m != null) row.molarity_m = parsed.molarity_m;
              if (parsed.purity_pct != null) row.purity_pct = parsed.purity_pct;
              if (parsed.cas) row.cas = parsed.cas;
            }
            setDirty(true);
            activeExp = await EOpenoteAPI.recalculate(activeExp);
            renderStoich();
            refreshReactionScheme();
            showToast(`Updated ${row.name || parsed.formula} (MW ${parsed.mw != null ? Number(parsed.mw).toFixed(2) : "?"})`);
          },
        });
      },
    });
  }

  function renderTLC() {
    if (!activeExp) return;
    TLCStudio.render(activeExp, {
      onChange: () => setDirty(true),
      onSaveSvg: async (plateId, svgStr) => {
        await EOpenoteAPI.updateExperiment(activeExp.id, activeExp);
        await EOpenoteAPI.saveTlcSvg(activeExp.id, plateId, svgStr);
        setDirty(false);
        showToast("TLC SVG snapshot saved into experiment folder.");
      },
    });
  }

  function renderAtts() {
    if (!activeExp) return;
    NMRViewer.renderAttachments(activeExp, {
      onDeleted: async () => {
        activeExp = await EOpenoteAPI.getExperiment(activeExp.id);
        renderAtts();
        showToast("Attachment deleted.");
      },
    });
  }

  async function selectExperiment(id) {
    if (isDirty && !confirm("You have unsaved changes. Discard and switch experiment?")) {
      return;
    }
    activeExp = await EOpenoteAPI.getExperiment(id);
    setDirty(false);
    renderSidebar();
    renderActiveExperiment();
  }

  async function createNewExperiment() {
    const newExp = {
      title: "New Organic Reaction",
      project: "General",
      status: "planned",
      temperature: "rt",
      duration: "12 h",
      atmosphere: "N2",
      reagents: [StoichUI.newReagentRow(true), StoichUI.newReagentRow(false)],
      solvents: [StoichUI.newSolventRow()],
      products: [StoichUI.newProductRow()],
      tlc_plates: [TLCStudio.defaultPlate(1)],
    };
    const saved = await EOpenoteAPI.createExperiment(newExp);
    experiments = await EOpenoteAPI.listExperiments();
    activeExp = saved;
    setDirty(false);
    renderSidebar();
    renderActiveExperiment();
    showToast(`Created ${saved.id}`);
  }

  async function saveCurrent() {
    if (!activeExp) return;
    const ae = document.activeElement;
    if (ae && ae.dataset && ae.dataset.editing === "1") {
      ae.blur();
    }
    StoichUI.cancelPendingCalc();
    recalcSeq++;
    const saved = await EOpenoteAPI.updateExperiment(activeExp.id, activeExp);
    activeExp = saved;
    experiments = await EOpenoteAPI.listExperiments();
    setDirty(false);
    renderSidebar();
    renderStoich();
    refreshReactionScheme();
    showToast(`Saved ${saved.id}`);
  }

  async function handleFilesUpload(fileList) {
    if (!activeExp || !fileList || !fileList.length) return;
    const cat = document.getElementById("att-category").value;
    const notes = document.getElementById("att-notes").value.trim();
    for (const file of fileList) {
      await EOpenoteAPI.uploadAttachment(activeExp.id, file, cat, notes);
    }
    document.getElementById("att-notes").value = "";
    activeExp = await EOpenoteAPI.getExperiment(activeExp.id);
    renderAtts();
    showToast(`Uploaded ${fileList.length} file(s).`);
  }

  async function init() {
    bindHeaderAndNotebook();

    document.getElementById("btn-new-exp").addEventListener("click", createNewExperiment);
    document.getElementById("btn-empty-new").addEventListener("click", createNewExperiment);
    document.getElementById("btn-save").addEventListener("click", saveCurrent);

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveCurrent();
      }
    });

    document.getElementById("btn-duplicate").addEventListener("click", async () => {
      if (!activeExp) return;
      const dup = await EOpenoteAPI.duplicateExperiment(activeExp.id);
      experiments = await EOpenoteAPI.listExperiments();
      activeExp = dup;
      setDirty(false);
      renderSidebar();
      renderActiveExperiment();
      showToast(`Duplicated as ${dup.id}`);
    });

    document.getElementById("btn-delete").addEventListener("click", async () => {
      if (!activeExp) return;
      if (!confirm(`Permanently delete ${activeExp.id} and all its local attachments?`)) return;
      await EOpenoteAPI.deleteExperiment(activeExp.id);
      experiments = await EOpenoteAPI.listExperiments();
      activeExp = experiments[0] || null;
      setDirty(false);
      renderSidebar();
      renderActiveExperiment();
      showToast("Experiment deleted.");
    });

    document.getElementById("btn-export-cdxml").addEventListener("click", () => {
      if (!activeExp) return;
      window.location.href = `/api/experiments/${encodeURIComponent(activeExp.id)}/export/cdxml`;
    });
    document.getElementById("btn-export-pdf").addEventListener("click", () => {
      if (!activeExp) return;
      window.location.href = `/api/experiments/${encodeURIComponent(activeExp.id)}/export/pdf`;
    });

    document.getElementById("btn-refresh-scheme").addEventListener("click", refreshReactionScheme);
    document.getElementById("btn-open-sketcher-new").addEventListener("click", () => {
      if (!activeExp) return;
      MolEditor.open({
        title: "Draw / Resolve Reactant, Base, or Metal Catalyst",
        onApply: async (parsed) => {
          const row = StoichUI.newReagentRow(activeExp.reagents.length === 0);
          row.name = parsed.display_name || parsed.formula || "Component";
          if (parsed.role && !row.is_limiting) row.role = parsed.role;
          row.smiles = parsed.canonical_smiles || "";
          row.molblock = parsed.molblock || "";
          row.formula = parsed.formula || "";
          row.mw = parsed.mw;
          row.exact_mass = parsed.exact_mass;
          if (parsed.density_g_ml != null) row.density_g_ml = parsed.density_g_ml;
          if (parsed.molarity_m != null) row.molarity_m = parsed.molarity_m;
          if (parsed.purity_pct != null) row.purity_pct = parsed.purity_pct;
          if (parsed.cas) row.cas = parsed.cas;
          activeExp.reagents.push(row);
          setDirty(true);
          activeExp = await EOpenoteAPI.recalculate(activeExp);
          renderStoich();
          refreshReactionScheme();
          showToast(`Added ${row.name} (MW ${parsed.mw != null ? Number(parsed.mw).toFixed(2) : "?"}) to stoichiometry table.`);
        },
      });
    });

    document.getElementById("cdxml-import-input").addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file || !activeExp) return;
      try {
        const res = await EOpenoteAPI.uploadCdxml(file);
        res.fragments.forEach((frag) => {
          const row = StoichUI.newReagentRow(activeExp.reagents.length === 0);
          row.name = `CDXML ${frag.formula}`;
          row.smiles = frag.canonical_smiles;
          row.molblock = frag.molblock;
          row.formula = frag.formula;
          row.mw = frag.mw;
          row.exact_mass = frag.exact_mass;
          activeExp.reagents.push(row);
        });
        setDirty(true);
        activeExp = await EOpenoteAPI.recalculate(activeExp);
        renderStoich();
        refreshReactionScheme();
        showToast(`Imported ${res.count} fragment(s) from .cdxml`);
      } catch (err) {
        showToast(`CDXML import failed: ${err.message}`);
      } finally {
        e.target.value = "";
      }
    });

    document.getElementById("btn-add-reagent").addEventListener("click", () => {
      if (!activeExp) return;
      activeExp.reagents.push(StoichUI.newReagentRow(activeExp.reagents.length === 0));
      setDirty(true);
      renderStoich();
    });
    document.getElementById("btn-add-solvent").addEventListener("click", () => {
      if (!activeExp) return;
      activeExp.solvents.push(StoichUI.newSolventRow());
      setDirty(true);
      renderStoich();
    });
    document.getElementById("btn-add-product").addEventListener("click", () => {
      if (!activeExp) return;
      activeExp.products.push(StoichUI.newProductRow());
      setDirty(true);
      renderStoich();
    });
    document.getElementById("btn-add-tlc").addEventListener("click", () => {
      if (!activeExp) return;
      activeExp.tlc_plates.push(TLCStudio.defaultPlate(activeExp.tlc_plates.length + 1));
      setDirty(true);
      renderTLC();
    });

    // Search & filters
    document.getElementById("exp-search").addEventListener("input", (e) => {
      searchQuery = e.target.value;
      renderSidebar();
    });
    document.querySelectorAll("#status-filters .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        document.querySelectorAll("#status-filters .pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        statusFilter = pill.dataset.status;
        renderSidebar();
      });
    });

    // Drag-and-drop file upload
    const dz = document.getElementById("drop-zone");
    const fileInput = document.getElementById("att-file-input");
    dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", (e) => {
      e.preventDefault();
      dz.classList.remove("dragover");
      handleFilesUpload(e.dataTransfer.files);
    });
    fileInput.addEventListener("change", (e) => {
      handleFilesUpload(e.target.files);
      e.target.value = "";
    });

    // Section nav active highlighting
    document.querySelectorAll(".sec-link").forEach((lnk) => {
      lnk.addEventListener("click", () => {
        document.querySelectorAll(".sec-link").forEach((l) => l.classList.remove("active"));
        lnk.classList.add("active");
      });
    });

    // Version check & status badge
    try {
      const h = await EOpenoteAPI.health();
      const verEl = document.getElementById("app-version-badge");
      if (verEl) {
        verEl.textContent = `v${h.version} · ${h.reagents_count ?? "?"} reagents`;
      }
      if (h.version && h.version !== "1.0.4") {
        showToast(`检测到旧版后端 (v${h.version}) 仍在运行！请先关闭旧的黑框窗口，再重新双击 e-openote.lnk。`);
      }
    } catch (_) {}

    // Initial load
    experiments = await EOpenoteAPI.listExperiments();
    if (experiments.length) {
      activeExp = experiments[0];
    }
    renderSidebar();
    renderActiveExperiment();
  }

  init().catch((err) => {
    console.error(err);
    showToast(`Failed to initialize e-openote: ${err.message}`);
  });
})();
