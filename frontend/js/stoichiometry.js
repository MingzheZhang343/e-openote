/* Signals-style live stoichiometry, solvent, and product tables */
window.StoichUI = (() => {
  const ROLES = ["reactant", "reagent", "catalyst", "ligand", "base", "acid", "additive"];
  const svgCache = new Map();
  let acMenu = null;
  let acAnchor = null;
  let calcTimer = null;
  let boundExp = null;

  function uid(prefix) {
    return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
  }

  function numOrNull(val) {
    if (val === "" || val === null || val === undefined) return null;
    const n = Number(val);
    return Number.isFinite(n) ? n : null;
  }

  function isTransientNumericInput(el) {
    if (el.validity && el.validity.badInput) return true;
    const raw = String(el.value ?? "").trim();
    if (raw === "" || raw === "-" || raw === "." || raw === "-.") return true;
    if (raw.endsWith(".")) return true;
    if (/^-?0+(\.0*)?$/.test(raw)) return true;
    return false;
  }

  function cancelPendingCalc() {
    clearTimeout(calcTimer);
    calcTimer = null;
  }

  function setInputIfNotEditing(el, value) {
    if (!el) return;
    if (el === document.activeElement && el.dataset.editing === "1") return;
    el.value = value ?? "";
  }

  function bindNumericInput(el, applyValue, { onChange, onRecalc, onInvalidate }) {
    el.addEventListener("input", () => {
      el.dataset.editing = "1";
      cancelPendingCalc();
      if (onInvalidate) onInvalidate();
      onChange();
      if (isTransientNumericInput(el)) {
        if (!(el.validity && el.validity.badInput) && el.value.trim() !== "") {
          applyValue(numOrNull(el.value), false);
        }
        return;
      }
      applyValue(numOrNull(el.value), false);
      calcTimer = setTimeout(() => onRecalc({ inPlace: true }), 320);
    });
    el.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        el.blur();
      }
    });
    el.addEventListener("blur", () => {
      if (el.dataset.editing !== "1") return;
      delete el.dataset.editing;
      cancelPendingCalc();
      applyValue(numOrNull(el.value), true);
      onRecalc({ inPlace: true });
    });
  }

  function fmtNum(val, d = 2) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "";
    return Number(val).toFixed(d);
  }

  function hideAutocomplete() {
    if (acMenu) acMenu.classList.add("hidden");
    acAnchor = null;
  }

  document.addEventListener("click", (e) => {
    if (acMenu && !acMenu.contains(e.target) && e.target !== acAnchor) {
      hideAutocomplete();
    }
  });

  async function showAutocomplete(inputEl, category, onPick) {
    acMenu = document.getElementById("autocomplete-menu");
    acAnchor = inputEl;
    const q = inputEl.value.trim();
    const items = await EOpenoteAPI.searchReagents(q, category);
    if (!items.length) {
      hideAutocomplete();
      return;
    }
    const rect = inputEl.getBoundingClientRect();
    acMenu.style.left = `${rect.left}px`;
    acMenu.style.top = `${rect.bottom + 2}px`;
    acMenu.innerHTML = "";
    items.forEach((it) => {
      const div = document.createElement("div");
      div.className = "ac-item";
      const extras = [
        it.mw ? `MW ${it.mw}` : "",
        it.density_g_ml ? `ρ ${it.density_g_ml}` : "",
        it.molarity_m ? `${it.molarity_m} M` : "",
        it.purity_pct && it.purity_pct < 100 ? `${it.purity_pct}%` : "",
      ].filter(Boolean).join(" · ");
      div.innerHTML = `<span class="ac-name">${escapeHtml(it.name)}</span><span class="ac-meta">${escapeHtml(extras)}</span>`;
      div.addEventListener("mousedown", (e) => {
        e.preventDefault();
        hideAutocomplete();
        onPick(it);
      });
      acMenu.appendChild(div);
    });
    acMenu.classList.remove("hidden");
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  const SUB_DIGITS = { "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉" };
  function fmtSub(s) {
    return String(s || "").replace(/[0-9]/g, (d) => SUB_DIGITS[d] || d);
  }

  async function loadThumbSvg(el, row) {
    const smiles = row.smiles || "";
    if (!smiles) {
      const label = row.name || row.formula || "";
      if (label) {
        const short = fmtSub(label.length > 10 ? label.slice(0, 10) : label);
        el.innerHTML = `<span style="font-family:Segoe UI,Arial,sans-serif;font-size:9.5px;font-weight:700;color:#0f2942;text-align:center;line-height:1.1;padding:2px;">${escapeHtml(short)}</span>`;
      } else {
        el.innerHTML = "<span>Draw</span>";
      }
      return;
    }
    if (svgCache.has(smiles)) {
      el.innerHTML = svgCache.get(smiles);
      return;
    }
    try {
      const parsed = await EOpenoteAPI.parseChem({ smiles });
      if (parsed.valid && parsed.svg) {
        svgCache.set(smiles, parsed.svg);
        el.innerHTML = parsed.svg;
      } else {
        el.innerHTML = `<span>${escapeHtml(fmtSub(row.name || "Invalid"))}</span>`;
      }
    } catch (_) {
      el.innerHTML = "<span>Err</span>";
    }
  }

  function yieldBadgeClass(y) {
    if (y === null || y === undefined) return "";
    if (y > 105) return "badge-red";
    if (y >= 80) return "badge-green";
    if (y >= 50) return "badge-amber";
    return "badge-red";
  }

  function updateSummaryAndWarnings(exp) {
    // Summary pills
    document.getElementById("stat-scale").textContent =
      exp.scale_mmol != null ? `${exp.scale_mmol.toFixed(2)} mmol` : "—";
    document.getElementById("stat-solvent").textContent =
      exp.total_solvent_ml != null ? `${exp.total_solvent_ml.toFixed(2)} mL` : "—";
    document.getElementById("stat-conc").textContent =
      exp.overall_concentration_m != null ? `${exp.overall_concentration_m.toFixed(3)} M` : "—";

    // Warnings
    const warnEl = document.getElementById("warnings-banner");
    if (exp.warnings && exp.warnings.length) {
      warnEl.innerHTML = exp.warnings.map((w) => `⚠ ${escapeHtml(w)}`).join("<br/>");
      warnEl.classList.remove("hidden");
    } else {
      warnEl.classList.add("hidden");
    }
  }

  function syncValues(exp) {
    boundExp = exp;
    updateSummaryAndWarnings(exp);

    const rRows = document.querySelectorAll("#reagents-tbody tr");
    const sRows = document.querySelectorAll("#solvents-tbody tr");
    const pRows = document.querySelectorAll("#products-tbody tr");
    const reagents = exp.reagents || [];
    const solvents = exp.solvents || [];
    const products = exp.products || [];

    if (
      rRows.length !== reagents.length ||
      sRows.length !== solvents.length ||
      pRows.length !== products.length
    ) {
      return false;
    }

    reagents.forEach((row, idx) => {
      const tr = rRows[idx];
      tr.className = row.is_limiting ? "is-limiting" : "";
      setInputIfNotEditing(tr.querySelector(".rg-mw"), row.mw ?? "");
      const eqEl = tr.querySelector(".rg-equiv");
      if (eqEl) {
        eqEl.readOnly = Boolean(row.is_limiting);
        setInputIfNotEditing(eqEl, row.equiv != null ? Number(row.equiv.toFixed(3)) : "");
      }
      setInputIfNotEditing(tr.querySelector(".rg-mmol"), row.mmol != null ? Number(row.mmol.toFixed(4)) : "");
      setInputIfNotEditing(tr.querySelector(".rg-mass"), row.mass_mg != null ? Number(row.mass_mg.toFixed(2)) : "");
      setInputIfNotEditing(tr.querySelector(".rg-vol"), row.volume_ml != null ? Number(row.volume_ml.toFixed(4)) : "");
      const volSpan = tr.querySelector(".vol-ul");
      if (volSpan) volSpan.textContent = row.volume_ml != null ? `${(row.volume_ml * 1000).toFixed(0)} µL` : "";
      setInputIfNotEditing(tr.querySelector(".rg-density"), row.density_g_ml ?? "");
      setInputIfNotEditing(tr.querySelector(".rg-molarity"), row.molarity_m ?? "");
      setInputIfNotEditing(tr.querySelector(".rg-purity"), row.purity_pct ?? 100);
    });

    solvents.forEach((s, idx) => {
      const tr = sRows[idx];
      setInputIfNotEditing(tr.querySelector(".sv-conc"), s.target_concentration_m ?? "");
      setInputIfNotEditing(tr.querySelector(".sv-ratio"), s.ml_per_mmol ?? "");
      setInputIfNotEditing(tr.querySelector(".sv-vol"), s.volume_ml != null ? Number(s.volume_ml.toFixed(3)) : "");
    });

    products.forEach((p, idx) => {
      const tr = pRows[idx];
      setInputIfNotEditing(tr.querySelector(".pr-mw"), p.mw ?? "");
      setInputIfNotEditing(tr.querySelector(".pr-coeff"), p.stoich_coeff ?? 1);
      setInputIfNotEditing(tr.querySelector(".pr-actual"), p.actual_mass_mg ?? "");
      setInputIfNotEditing(tr.querySelector(".pr-nmry"), p.nmr_yield_pct ?? "");
      setInputIfNotEditing(tr.querySelector(".pr-rsm"), p.rsm_pct ?? "");
      const theoEl = tr.querySelector(".pr-theo");
      if (theoEl) theoEl.textContent = fmtNum(p.theoretical_mass_mg, 1);
      const isoEl = tr.querySelector(".pr-iso-cell");
      if (isoEl) {
        isoEl.innerHTML = p.isolated_yield_pct != null
          ? `<span class="badge-yield ${yieldBadgeClass(p.isolated_yield_pct)}">${p.isolated_yield_pct.toFixed(1)}%</span>`
          : "—";
      }
      const mbEl = tr.querySelector(".pr-mb-cell");
      if (mbEl) {
        mbEl.innerHTML = p.mass_balance_pct != null
          ? `<span class="badge-yield ${p.mass_balance_pct < 70 ? "badge-red" : "badge-green"}">${p.mass_balance_pct.toFixed(1)}%</span>`
          : "—";
      }
    });

    return true;
  }

  function render(exp, callbacks) {
    const { onChange, onRecalc, onOpenSketcher, onInvalidate } = callbacks;
    boundExp = exp;

    updateSummaryAndWarnings(exp);

    // --- Reagents Table ---
    const rBody = document.getElementById("reagents-tbody");
    rBody.innerHTML = "";
    (exp.reagents || []).forEach((row, idx) => {
      const tr = document.createElement("tr");
      if (row.is_limiting) tr.className = "is-limiting";

      const volUl = row.volume_ml != null ? `${(row.volume_ml * 1000).toFixed(0)} µL` : "";

      tr.innerHTML = `
        <td style="text-align:center;">
          <input type="radio" name="lim_radio" ${row.is_limiting ? "checked" : ""} title="Set as limiting reagent" />
        </td>
        <td>
          <select class="rg-role">
            ${ROLES.map((r) => `<option value="${r}" ${row.role === r ? "selected" : ""}>${r}</option>`).join("")}
          </select>
        </td>
        <td><div class="struct-thumb" title="Click to draw or edit structure"></div></td>
        <td class="cell-name"><input type="text" class="rg-name" value="${escapeHtml(row.name)}" placeholder="Reagent name..." /></td>
        <td class="cell-smiles">
          <input type="text" class="rg-smiles" value="${escapeHtml(row.smiles)}" placeholder="SMILES..." />
          <div class="cell-formula">${escapeHtml(row.formula || "")}</div>
        </td>
        <td><input type="number" step="any" class="rg-mw" value="${row.mw ?? ""}" /></td>
        <td><input type="number" step="any" class="rg-equiv" value="${row.equiv != null ? Number(row.equiv.toFixed(3)) : ""}" ${row.is_limiting ? "readonly" : ""} /></td>
        <td><input type="number" step="any" class="rg-mmol" value="${row.mmol != null ? Number(row.mmol.toFixed(4)) : ""}" /></td>
        <td><input type="number" step="any" class="rg-mass" value="${row.mass_mg != null ? Number(row.mass_mg.toFixed(2)) : ""}" /></td>
        <td>
          <input type="number" step="any" class="rg-vol" value="${row.volume_ml != null ? Number(row.volume_ml.toFixed(4)) : ""}" />
          <span class="vol-ul">${volUl}</span>
        </td>
        <td><input type="number" step="any" class="rg-density" value="${row.density_g_ml ?? ""}" /></td>
        <td><input type="number" step="any" class="rg-molarity" value="${row.molarity_m ?? ""}" /></td>
        <td><input type="number" step="any" class="rg-purity" value="${row.purity_pct ?? 100}" style="width:54px;" /></td>
        <td><button class="row-del" title="Remove row">&times;</button></td>
      `;

      const liveRow = () => (boundExp && boundExp.reagents ? boundExp.reagents[idx] : row);
      const thumb = tr.querySelector(".struct-thumb");
      loadThumbSvg(thumb, row);
      thumb.addEventListener("click", () => onOpenSketcher("reagent", idx));

      tr.querySelector('input[type="radio"]').addEventListener("change", () => {
        boundExp.reagents.forEach((r, i) => (r.is_limiting = i === idx));
        onChange();
        onRecalc();
      });
      tr.querySelector(".rg-role").addEventListener("change", (e) => {
        const cur = liveRow();
        if (cur) cur.role = e.target.value;
        onChange();
        onRecalc(true);
      });

      const nameInput = tr.querySelector(".rg-name");
      nameInput.addEventListener("input", (e) => {
        const cur = liveRow();
        if (cur) cur.name = e.target.value;
        onChange();
        showAutocomplete(nameInput, "", (picked) => {
          const target = liveRow();
          if (!target) return;
          target.name = picked.name;
          target.role = picked.role || target.role;
          target.smiles = picked.smiles || "";
          target.mw = picked.mw;
          target.density_g_ml = picked.density_g_ml;
          target.molarity_m = picked.molarity_m;
          target.purity_pct = picked.purity_pct ?? 100;
          target.cas = picked.cas || "";
          onChange();
          if (target.smiles) {
            EOpenoteAPI.parseChem({ smiles: target.smiles }).then((p) => {
              const latest = liveRow();
              if (latest && p.valid) {
                latest.formula = p.formula;
                latest.exact_mass = p.exact_mass;
                latest.molblock = p.molblock;
                if (!latest.mw) latest.mw = p.mw;
                if (p.svg) svgCache.set(latest.smiles, p.svg);
              }
              onRecalc(true);
            });
          } else {
            onRecalc(true);
          }
        });
      });
      nameInput.addEventListener("focus", () => {
        if (nameInput.value.trim().length > 0) {
          showAutocomplete(nameInput, "", (picked) => {
            const target = liveRow();
            if (!target) return;
            target.name = picked.name;
            target.smiles = picked.smiles || target.smiles;
            target.mw = picked.mw ?? target.mw;
            target.density_g_ml = picked.density_g_ml ?? target.density_g_ml;
            target.molarity_m = picked.molarity_m ?? target.molarity_m;
            target.purity_pct = picked.purity_pct ?? 100;
            onRecalc(true);
          });
        }
      });

      tr.querySelector(".rg-smiles").addEventListener("change", async (e) => {
        const cur = liveRow();
        if (!cur) return;
        cur.smiles = e.target.value.trim();
        if (cur.smiles) {
          const parsed = await EOpenoteAPI.parseChem({ smiles: cur.smiles });
          const latest = liveRow();
          if (latest && parsed.valid) {
            latest.smiles = parsed.canonical_smiles;
            latest.formula = parsed.formula;
            latest.mw = parsed.mw;
            latest.exact_mass = parsed.exact_mass;
            latest.molblock = parsed.molblock;
            if (parsed.svg) svgCache.set(latest.smiles, parsed.svg);
          }
        } else {
          cur.formula = "";
          cur.molblock = "";
        }
        onChange();
        onRecalc(true);
      });

      const numOpts = { onChange, onRecalc, onInvalidate };
      bindNumericInput(tr.querySelector(".rg-mw"), (v) => { const cur = liveRow(); if (cur) cur.mw = v; }, numOpts);
      bindNumericInput(tr.querySelector(".rg-equiv"), (v) => { const cur = liveRow(); if (cur) { cur.equiv = v; cur.input_mode = "equiv"; } }, numOpts);
      bindNumericInput(tr.querySelector(".rg-mmol"), (v) => { const cur = liveRow(); if (cur) { cur.mmol = v; cur.input_mode = "mmol"; } }, numOpts);
      bindNumericInput(tr.querySelector(".rg-mass"), (v) => { const cur = liveRow(); if (cur) { cur.mass_mg = v; cur.input_mode = "mass_mg"; } }, numOpts);
      bindNumericInput(tr.querySelector(".rg-vol"), (v) => { const cur = liveRow(); if (cur) { cur.volume_ml = v; cur.input_mode = "volume_ml"; } }, numOpts);
      bindNumericInput(tr.querySelector(".rg-density"), (v) => { const cur = liveRow(); if (cur) cur.density_g_ml = v; }, numOpts);
      bindNumericInput(tr.querySelector(".rg-molarity"), (v) => { const cur = liveRow(); if (cur) cur.molarity_m = v; }, numOpts);
      bindNumericInput(tr.querySelector(".rg-purity"), (v, isCommit) => { const cur = liveRow(); if (cur) cur.purity_pct = isCommit ? (v ?? 100) : v; }, numOpts);
      tr.querySelector(".row-del").addEventListener("click", () => {
        boundExp.reagents.splice(idx, 1);
        onChange();
        onRecalc(true);
      });

      rBody.appendChild(tr);
    });

    // --- Solvents Table ---
    const sBody = document.getElementById("solvents-tbody");
    sBody.innerHTML = "";
    (exp.solvents || []).forEach((s, idx) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="cell-name"><input type="text" class="sv-name" value="${escapeHtml(s.name)}" placeholder="e.g. THF, DCM..." /></td>
        <td>
          <select class="sv-mode">
            <option value="concentration" ${s.mode === "concentration" ? "selected" : ""}>Target Conc (M)</option>
            <option value="ml_per_mmol" ${s.mode === "ml_per_mmol" ? "selected" : ""}>mL / mmol</option>
            <option value="fixed_ml" ${s.mode === "fixed_ml" ? "selected" : ""}>Fixed Volume (mL)</option>
          </select>
        </td>
        <td><input type="number" step="any" class="sv-conc" value="${s.target_concentration_m ?? ""}" ${s.mode === "concentration" ? "" : "readonly"} /></td>
        <td><input type="number" step="any" class="sv-ratio" value="${s.ml_per_mmol ?? ""}" ${s.mode === "ml_per_mmol" ? "" : "readonly"} /></td>
        <td><input type="number" step="any" class="sv-vol" value="${s.volume_ml != null ? Number(s.volume_ml.toFixed(3)) : ""}" ${s.mode === "fixed_ml" ? "" : "readonly"} /></td>
        <td><input type="text" class="sv-notes" value="${escapeHtml(s.notes)}" placeholder="dry, degassed..." style="min-width:140px;" /></td>
        <td><button class="row-del" title="Remove solvent">&times;</button></td>
      `;

      const liveSolvent = () => (boundExp && boundExp.solvents ? boundExp.solvents[idx] : s);
      const svName = tr.querySelector(".sv-name");
      svName.addEventListener("input", (e) => {
        const cur = liveSolvent();
        if (cur) cur.name = e.target.value;
        onChange();
        showAutocomplete(svName, "solvent", (picked) => {
          const target = liveSolvent();
          if (!target) return;
          target.name = picked.name;
          target.smiles = picked.smiles || "";
          target.mw = picked.mw;
          target.density_g_ml = picked.density_g_ml;
          onChange();
          onRecalc();
        });
      });
      tr.querySelector(".sv-mode").addEventListener("change", (e) => {
        const cur = liveSolvent();
        if (cur) cur.mode = e.target.value;
        onChange();
        onRecalc();
      });
      const numOpts = { onChange, onRecalc, onInvalidate };
      bindNumericInput(tr.querySelector(".sv-conc"), (v) => { const cur = liveSolvent(); if (cur) cur.target_concentration_m = v; }, numOpts);
      bindNumericInput(tr.querySelector(".sv-ratio"), (v) => { const cur = liveSolvent(); if (cur) cur.ml_per_mmol = v; }, numOpts);
      bindNumericInput(tr.querySelector(".sv-vol"), (v) => { const cur = liveSolvent(); if (cur) cur.volume_ml = v; }, numOpts);
      tr.querySelector(".sv-notes").addEventListener("input", (e) => {
        const cur = liveSolvent();
        if (cur) cur.notes = e.target.value;
        onChange();
      });
      tr.querySelector(".row-del").addEventListener("click", () => {
        boundExp.solvents.splice(idx, 1);
        onChange();
        onRecalc();
      });
      sBody.appendChild(tr);
    });

    // --- Products Table ---
    const pBody = document.getElementById("products-tbody");
    pBody.innerHTML = "";
    (exp.products || []).forEach((p, idx) => {
      const tr = document.createElement("tr");
      const yBadge = p.isolated_yield_pct != null
        ? `<span class="badge-yield ${yieldBadgeClass(p.isolated_yield_pct)}">${p.isolated_yield_pct.toFixed(1)}%</span>`
        : "—";
      const mbBadge = p.mass_balance_pct != null
        ? `<span class="badge-yield ${p.mass_balance_pct < 70 ? "badge-red" : "badge-green"}">${p.mass_balance_pct.toFixed(1)}%</span>`
        : "—";

      tr.innerHTML = `
        <td><div class="struct-thumb" title="Click to draw or edit product structure"></div></td>
        <td class="cell-name"><input type="text" class="pr-name" value="${escapeHtml(p.name)}" placeholder="Product name..." /></td>
        <td class="cell-smiles">
          <input type="text" class="pr-smiles" value="${escapeHtml(p.smiles)}" placeholder="SMILES..." />
          <div class="cell-formula">${escapeHtml(p.formula || "")}</div>
        </td>
        <td><input type="number" step="any" class="pr-mw" value="${p.mw ?? ""}" /></td>
        <td><input type="number" step="any" class="pr-coeff" value="${p.stoich_coeff ?? 1}" style="width:48px;" /></td>
        <td class="cell-calc pr-theo">${fmtNum(p.theoretical_mass_mg, 1)}</td>
        <td><input type="number" step="any" class="pr-actual" value="${p.actual_mass_mg ?? ""}" /></td>
        <td class="cell-calc pr-iso-cell">${yBadge}</td>
        <td><input type="number" step="any" class="pr-nmry" value="${p.nmr_yield_pct ?? ""}" style="width:58px;" /></td>
        <td><input type="number" step="any" class="pr-rsm" value="${p.rsm_pct ?? ""}" style="width:54px;" /></td>
        <td class="cell-calc pr-mb-cell">${mbBadge}</td>
        <td><button class="row-del" title="Remove product">&times;</button></td>
      `;

      const liveProduct = () => (boundExp && boundExp.products ? boundExp.products[idx] : p);
      const thumb = tr.querySelector(".struct-thumb");
      loadThumbSvg(thumb, p);
      thumb.addEventListener("click", () => onOpenSketcher("product", idx));

      tr.querySelector(".pr-name").addEventListener("input", (e) => {
        const cur = liveProduct();
        if (cur) cur.name = e.target.value;
        onChange();
      });
      tr.querySelector(".pr-smiles").addEventListener("change", async (e) => {
        const cur = liveProduct();
        if (!cur) return;
        cur.smiles = e.target.value.trim();
        if (cur.smiles) {
          const parsed = await EOpenoteAPI.parseChem({ smiles: cur.smiles });
          const latest = liveProduct();
          if (latest && parsed.valid) {
            latest.smiles = parsed.canonical_smiles;
            latest.formula = parsed.formula;
            latest.mw = parsed.mw;
            latest.exact_mass = parsed.exact_mass;
            latest.molblock = parsed.molblock;
            if (parsed.svg) svgCache.set(latest.smiles, parsed.svg);
          }
        } else {
          cur.formula = "";
          cur.molblock = "";
        }
        onChange();
        onRecalc(true);
      });
      const numOpts = { onChange, onRecalc, onInvalidate };
      bindNumericInput(tr.querySelector(".pr-mw"), (v) => { const cur = liveProduct(); if (cur) cur.mw = v; }, numOpts);
      bindNumericInput(tr.querySelector(".pr-coeff"), (v, isCommit) => { const cur = liveProduct(); if (cur) cur.stoich_coeff = isCommit ? (v ?? 1) : v; }, numOpts);
      bindNumericInput(tr.querySelector(".pr-actual"), (v) => { const cur = liveProduct(); if (cur) cur.actual_mass_mg = v; }, numOpts);
      bindNumericInput(tr.querySelector(".pr-nmry"), (v) => { const cur = liveProduct(); if (cur) cur.nmr_yield_pct = v; }, numOpts);
      bindNumericInput(tr.querySelector(".pr-rsm"), (v) => { const cur = liveProduct(); if (cur) cur.rsm_pct = v; }, numOpts);
      tr.querySelector(".row-del").addEventListener("click", () => {
        boundExp.products.splice(idx, 1);
        onChange();
        onRecalc(true);
      });

      pBody.appendChild(tr);
    });
  }

  function newReagentRow(isFirst = false) {
    return {
      id: uid("rg"),
      name: "",
      role: isFirst ? "reactant" : "reagent",
      smiles: "",
      molblock: "",
      formula: "",
      mw: null,
      exact_mass: null,
      is_limiting: isFirst,
      equiv: isFirst ? 1.0 : 1.1,
      mmol: isFirst ? 1.0 : null,
      mass_mg: null,
      volume_ml: null,
      density_g_ml: null,
      molarity_m: null,
      purity_pct: 100.0,
      cas: "",
      notes: "",
      input_mode: isFirst ? "mmol" : "equiv",
    };
  }

  function newSolventRow() {
    return {
      id: uid("sv"),
      name: "",
      smiles: "",
      mw: null,
      density_g_ml: null,
      mode: "concentration",
      target_concentration_m: 0.2,
      ml_per_mmol: 5.0,
      volume_ml: null,
      notes: "",
    };
  }

  function newProductRow() {
    return {
      id: uid("pr"),
      name: "",
      smiles: "",
      molblock: "",
      formula: "",
      mw: null,
      exact_mass: null,
      stoich_coeff: 1.0,
      theoretical_mmol: null,
      theoretical_mass_mg: null,
      actual_mass_mg: null,
      actual_mmol: null,
      isolated_yield_pct: null,
      nmr_yield_pct: null,
      conversion_pct: null,
      rsm_pct: null,
      mass_balance_pct: null,
      notes: "",
    };
  }

  return { render, syncValues, cancelPendingCalc, newReagentRow, newSolventRow, newProductRow, cacheSvg: (s, svg) => svgCache.set(s, svg) };
})();
