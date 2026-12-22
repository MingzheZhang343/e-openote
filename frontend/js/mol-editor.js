/* 100% offline HTML5 Canvas 2D chemical structure sketcher with V2000 Molfile I/O */
window.MolEditor = (() => {
  const modal = document.getElementById("sketcher-modal");
  const canvas = document.getElementById("sketcher-canvas");
  const ctx = canvas.getContext("2d");
  const smilesInput = document.getElementById("sketcher-smiles");
  const queryInput = document.getElementById("sketcher-query");
  const formulaOverlay = document.getElementById("sketcher-formula-preview");
  const formulaSvgEl = document.getElementById("sketcher-formula-svg");
  const formulaMetaEl = document.getElementById("sketcher-formula-meta");
  const ptDrawer = document.getElementById("sketcher-pt-drawer");
  const customAtomInput = document.getElementById("sketcher-custom-atom");
  const propsEl = document.getElementById("sketcher-props");

  const BOND_LEN = 46;
  const HIT_RADIUS = 13;

  let atoms = []; // {id, elem, x, y, charge}
  let bonds = []; // {a, b, order, stereo} stereo: 0|1(wedge)|6(dash)
  let nextAtomId = 1;
  let tool = "bond-1";
  let activeAtomElem = "C";
  let hoverAtom = null;
  let hoverBond = null;
  let dragStartAtom = null;
  let dragPos = null;
  let createdNewAtomOnDown = false;
  let movingAtom = null;
  let undoStack = [];
  let redoStack = [];
  let onApplyCb = null;
  let lastParsed = null;

  const ATOM_COLORS = {
    C: "#0f172a",
    N: "#2563eb",
    O: "#dc2626",
    S: "#b45309",
    P: "#ea580c",
    F: "#059669",
    Cl: "#16a34a",
    Br: "#991b1b",
    I: "#7e22ce",
    B: "#db2777",
    Si: "#475569",
    Pd: "#0369a1",
    Pt: "#334155",
    Ni: "#0f766e",
    Cu: "#b45309",
    Fe: "#9a3412",
    Co: "#1d4ed8",
    Mn: "#6d28d9",
    Ru: "#0e7490",
    Rh: "#155e75",
    Ir: "#3730a3",
    Au: "#a16207",
    Ag: "#475569",
    Zn: "#4338ca",
    Mg: "#15803d",
    Li: "#be123c",
    Na: "#7c3aed",
    K: "#9333ea",
    Cs: "#7e22ce",
  };

  const PERIODIC_ELEMENTS = [
    "H","He","Li","Be","B","C","N","O","F","Ne",
    "Na","Mg","Al","Si","P","S","Cl","Ar","K","Ca",
    "Sc","Ti","V","Cr","Mn","Fe","Co","Ni","Cu","Zn",
    "Ga","Ge","As","Se","Br","Kr","Rb","Sr","Y","Zr",
    "Nb","Mo","Tc","Ru","Rh","Pd","Ag","Cd","In","Sn",
    "Sb","Te","I","Xe","Cs","Ba","La","Ce","Pr","Nd",
    "Pm","Sm","Eu","Gd","Tb","Dy","Ho","Er","Tm","Yb",
    "Lu","Hf","Ta","W","Re","Os","Ir","Pt","Au","Hg",
    "Tl","Pb","Bi","Po","At","Rn","Fr","Ra","Ac","Th",
    "Pa","U","Np","Pu","Am","Cm","Bk","Cf","Es","Fm",
    "Md","No","Lr",
  ];
  const NON_METALS = new Set(["H","He","B","C","N","O","F","Ne","Si","P","S","Cl","Ar","As","Se","Br","Kr","Te","I","Xe","At","Rn"]);

  function showFormulaOverlay(parsed) {
    if (!parsed) {
      formulaOverlay.classList.add("hidden");
      return;
    }
    formulaSvgEl.innerHTML = parsed.svg || "";
    const info = [
      parsed.display_name ? `<strong>${escapeHtml(parsed.display_name)}</strong>` : "",
      parsed.formula ? `Formula: ${escapeHtml(parsed.formula)}` : "",
      parsed.mw != null ? `MW: ${Number(parsed.mw).toFixed(2)}` : "",
      parsed.exact_mass != null ? `Exact: ${Number(parsed.exact_mass).toFixed(4)}` : "",
      parsed.cas ? `CAS: ${escapeHtml(parsed.cas)}` : "",
    ].filter(Boolean).join(" &nbsp;|&nbsp; ");
    formulaMetaEl.innerHTML = info;
    formulaOverlay.classList.remove("hidden");
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toast(msg) {
    if (typeof window.showToast === "function") window.showToast(msg);
  }

  function hideAutocompleteMenu() {
    const menu = document.getElementById("autocomplete-menu");
    if (menu) menu.classList.add("hidden");
  }

  function setActiveAtom(symbol) {
    const clean = (symbol || "").trim();
    if (!clean) return;
    const norm = clean[0].toUpperCase() + clean.slice(1).toLowerCase();
    activeAtomElem = norm;
    const badge = document.getElementById("active-atom-badge");
    if (badge) badge.textContent = `Brush: ${norm}`;
    document.querySelectorAll("#atom-palette .atom-btn, #metal-palette .atom-btn, #sketcher-pt-drawer .pt-cell").forEach((b) => {
      b.classList.toggle("active", (b.dataset.atom || b.dataset.el) === norm);
    });
    // Switch out of select/erase/ring tools when picking an element to draw with
    if (tool === "erase" || tool === "select" || tool.startsWith("charge-")) {
      tool = "bond-1";
      document.querySelectorAll(".sketcher-toolbar .tool-btn[data-tool]").forEach((b) => {
        b.classList.toggle("active", b.dataset.tool === "bond-1");
      });
    }
    showFormulaOverlay(null);
    toast(`Active atom: ${norm}`);
  }

  function buildPeriodicTable() {
    if (!ptDrawer || ptDrawer.dataset.built) return;
    ptDrawer.dataset.built = "1";
    PERIODIC_ELEMENTS.forEach((sym) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `pt-cell ${NON_METALS.has(sym) ? "" : "pt-metal"} ${sym === activeAtomElem ? "active" : ""}`;
      btn.dataset.el = sym;
      btn.textContent = sym;
      btn.title = `Select element ${sym}`;
      btn.addEventListener("click", () => {
        setActiveAtom(sym);
        showFormulaOverlay(null);
      });
      ptDrawer.appendChild(btn);
    });
  }

  function snapshot() {
    undoStack.push(JSON.stringify({ atoms, bonds, nextAtomId }));
    if (undoStack.length > 50) undoStack.shift();
    redoStack = [];
  }

  function restoreSnapshot(str) {
    const data = JSON.parse(str);
    atoms = data.atoms;
    bonds = data.bonds;
    nextAtomId = data.nextAtomId;
    render();
    scheduleAnalyze();
  }

  function getAtomById(id) {
    return atoms.find((a) => a.id === id);
  }

  function canvasCoords(e) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * canvas.width,
      y: ((e.clientY - rect.top) / rect.height) * canvas.height,
    };
  }

  function findAtomAt(x, y) {
    let best = null;
    let bestD = HIT_RADIUS;
    for (const a of atoms) {
      const d = Math.hypot(a.x - x, a.y - y);
      if (d < bestD) {
        bestD = d;
        best = a;
      }
    }
    return best;
  }

  function findBondAt(x, y) {
    let best = null;
    let bestD = 9;
    for (const b of bonds) {
      const a1 = getAtomById(b.a);
      const a2 = getAtomById(b.b);
      if (!a1 || !a2) continue;
      const dx = a2.x - a1.x;
      const dy = a2.y - a1.y;
      const lenSq = dx * dx + dy * dy;
      if (lenSq < 1) continue;
      let t = ((x - a1.x) * dx + (y - a1.y) * dy) / lenSq;
      t = Math.max(0.05, Math.min(0.95, t));
      const px = a1.x + t * dx;
      const py = a1.y + t * dy;
      const d = Math.hypot(x - px, y - py);
      if (d < bestD) {
        bestD = d;
        best = b;
      }
    }
    return best;
  }

  function addBondOrUpdate(id1, id2, order, stereo) {
    if (id1 === id2) return;
    const existing = bonds.find((b) => (b.a === id1 && b.b === id2) || (b.a === id2 && b.b === id1));
    if (existing) {
      if (existing.order === order && existing.stereo === stereo && stereo === 0 && order === 1) {
        existing.order = 2;
      } else {
        existing.order = order;
        existing.stereo = stereo;
        existing.a = id1;
        existing.b = id2;
      }
    } else {
      bonds.push({ a: id1, b: id2, order, stereo });
    }
  }

  function addRingAt(cx, cy, n, aromatic = false, attachAtom = null) {
    const r = BOND_LEN / (2 * Math.sin(Math.PI / n));
    let startAngle = -Math.PI / 2;
    let centerX = cx;
    let centerY = cy;
    const ringIds = [];

    if (attachAtom) {
      const existingNeighbors = bonds
        .filter((b) => b.a === attachAtom.id || b.b === attachAtom.id)
        .map((b) => getAtomById(b.a === attachAtom.id ? b.b : b.a))
        .filter(Boolean);
      let outAngle = 0;
      if (existingNeighbors.length > 0) {
        const vx = existingNeighbors.reduce((s, nb) => s + (nb.x - attachAtom.x), 0);
        const vy = existingNeighbors.reduce((s, nb) => s + (nb.y - attachAtom.y), 0);
        outAngle = Math.atan2(-vy, -vx);
      }
      centerX = attachAtom.x + Math.cos(outAngle) * r;
      centerY = attachAtom.y + Math.sin(outAngle) * r;
      startAngle = Math.atan2(attachAtom.y - centerY, attachAtom.x - centerX);
    }

    for (let i = 0; i < n; i++) {
      const ang = startAngle + (i * 2 * Math.PI) / n;
      const px = centerX + r * Math.cos(ang);
      const py = centerY + r * Math.sin(ang);
      const near = findAtomAt(px, py);
      if (near) {
        ringIds.push(near.id);
      } else {
        const na = { id: nextAtomId++, elem: "C", x: px, y: py, charge: 0 };
        atoms.push(na);
        ringIds.push(na.id);
      }
    }

    for (let i = 0; i < n; i++) {
      const id1 = ringIds[i];
      const id2 = ringIds[(i + 1) % n];
      const order = aromatic && i % 2 === 0 ? 2 : 1;
      addBondOrUpdate(id1, id2, order, 0);
    }
  }

  function toMolblock() {
    if (!atoms.length) return "";
    const scale = 1.5 / BOND_LEN;
    const cx = atoms.reduce((s, a) => s + a.x, 0) / atoms.length;
    const cy = atoms.reduce((s, a) => s + a.y, 0) / atoms.length;

    const lines = [
      "e-openote sketcher",
      "  e-openote2D",
      "",
      `${String(atoms.length).padStart(3)}${String(bonds.length).padStart(3)}  0  0  0  0  0  0  0  0999 V2000`,
    ];
    const idToIdx = new Map();
    atoms.forEach((a, i) => {
      idToIdx.set(a.id, i + 1);
      const x = ((a.x - cx) * scale).toFixed(4).padStart(10);
      const y = (-(a.y - cy) * scale).toFixed(4).padStart(10);
      const z = "0.0000".padStart(10);
      const sym = a.elem.padEnd(3);
      let chgCode = 0;
      if (a.charge === 1) chgCode = 3;
      else if (a.charge === 2) chgCode = 2;
      else if (a.charge === -1) chgCode = 5;
      else if (a.charge === -2) chgCode = 6;
      lines.push(`${x}${y}${z} ${sym} 0${String(chgCode).padStart(3)}  0  0  0  0  0  0  0  0  0  0`);
    });
    bonds.forEach((b) => {
      const i1 = String(idToIdx.get(b.a)).padStart(3);
      const i2 = String(idToIdx.get(b.b)).padStart(3);
      const ord = String(b.order === 4 ? 4 : Math.round(b.order)).padStart(3);
      const st = String(b.stereo || 0).padStart(3);
      lines.push(`${i1}${i2}${ord}${st}  0  0  0`);
    });
    lines.push("M  END");
    return lines.join("\n");
  }

  function loadMolblock(molblock) {
    if (!molblock) return;
    const lines = molblock.split(/\r?\n/);
    if (lines.length < 4) return;
    const counts = lines[3];
    const nAtoms = parseInt(counts.slice(0, 3).trim(), 10);
    const nBonds = parseInt(counts.slice(3, 6).trim(), 10);
    if (!Number.isFinite(nAtoms) || nAtoms <= 0) return;

    const rawAtoms = [];
    for (let i = 0; i < nAtoms; i++) {
      const ln = lines[4 + i] || "";
      const x = parseFloat(ln.slice(0, 10).trim()) || 0;
      const y = parseFloat(ln.slice(10, 20).trim()) || 0;
      const elem = (ln.slice(31, 34).trim() || "C");
      const chgCode = parseInt(ln.slice(36, 39).trim(), 10) || 0;
      let charge = 0;
      if (chgCode === 3) charge = 1;
      else if (chgCode === 2) charge = 2;
      else if (chgCode === 5) charge = -1;
      else if (chgCode === 6) charge = -2;
      rawAtoms.push({ elem, x, y, charge });
    }
    const rawBonds = [];
    for (let i = 0; i < nBonds; i++) {
      const ln = lines[4 + nAtoms + i] || "";
      const a = parseInt(ln.slice(0, 3).trim(), 10);
      const b = parseInt(ln.slice(3, 6).trim(), 10);
      const order = parseInt(ln.slice(6, 9).trim(), 10) || 1;
      const stereo = parseInt(ln.slice(9, 12).trim(), 10) || 0;
      if (a >= 1 && b >= 1 && a <= nAtoms && b <= nAtoms) {
        rawBonds.push({ a, b, order: order === 4 ? 1 : order, stereo });
      }
    }

    // Center and scale to canvas
    const xs = rawAtoms.map((a) => a.x);
    const ys = rawAtoms.map((a) => a.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs);
    const minY = Math.min(...ys), maxY = Math.max(...ys);
    const spanX = maxX - minX || 1;
    const spanY = maxY - minY || 1;
    const maxScale = Math.min((canvas.width - 120) / spanX, (canvas.height - 100) / spanY, BOND_LEN / 1.15);
    const scale = Math.max(16, Math.min(maxScale, 42));
    const midX = (minX + maxX) / 2;
    const midY = (minY + maxY) / 2;

    atoms = rawAtoms.map((a, idx) => ({
      id: idx + 1,
      elem: a.elem,
      x: canvas.width / 2 + (a.x - midX) * scale,
      y: canvas.height / 2 - (a.y - midY) * scale,
      charge: a.charge,
    }));
    bonds = rawBonds;
    nextAtomId = atoms.length + 1;
    render();
  }

  function render() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Subtle dot grid
    ctx.fillStyle = "#e2e8f0";
    for (let gx = 20; gx < canvas.width; gx += 28) {
      for (let gy = 20; gy < canvas.height; gy += 28) {
        ctx.fillRect(gx, gy, 1.5, 1.5);
      }
    }

    // Draw bonds
    for (const b of bonds) {
      const a1 = getAtomById(b.a);
      const a2 = getAtomById(b.b);
      if (!a1 || !a2) continue;
      const isHover = hoverBond === b;
      ctx.strokeStyle = isHover ? "#0284c7" : "#0f172a";
      ctx.fillStyle = isHover ? "#0284c7" : "#0f172a";
      ctx.lineWidth = isHover ? 2.6 : 1.9;
      ctx.lineCap = "round";

      const dx = a2.x - a1.x;
      const dy = a2.y - a1.y;
      const len = Math.hypot(dx, dy) || 1;
      const nx = -dy / len;
      const ny = dx / len;

      if (b.stereo === 1) {
        // Wedge bond
        ctx.beginPath();
        ctx.moveTo(a1.x, a1.y);
        ctx.lineTo(a2.x + nx * 4.5, a2.y + ny * 4.5);
        ctx.lineTo(a2.x - nx * 4.5, a2.y - ny * 4.5);
        ctx.closePath();
        ctx.fill();
      } else if (b.stereo === 6) {
        // Dash bond
        const steps = 6;
        for (let i = 1; i <= steps; i++) {
          const t = i / steps;
          const half = 4.5 * t;
          const px = a1.x + dx * t;
          const py = a1.y + dy * t;
          ctx.beginPath();
          ctx.moveTo(px + nx * half, py + ny * half);
          ctx.lineTo(px - nx * half, py - ny * half);
          ctx.stroke();
        }
      } else if (b.order === 2) {
        const off = 3.1;
        ctx.beginPath();
        ctx.moveTo(a1.x + nx * off, a1.y + ny * off);
        ctx.lineTo(a2.x + nx * off, a2.y + ny * off);
        ctx.moveTo(a1.x - nx * off, a1.y - ny * off);
        ctx.lineTo(a2.x - nx * off, a2.y - ny * off);
        ctx.stroke();
      } else if (b.order === 3) {
        const off = 4.2;
        ctx.beginPath();
        ctx.moveTo(a1.x, a1.y);
        ctx.lineTo(a2.x, a2.y);
        ctx.moveTo(a1.x + nx * off, a1.y + ny * off);
        ctx.lineTo(a2.x + nx * off, a2.y + ny * off);
        ctx.moveTo(a1.x - nx * off, a1.y - ny * off);
        ctx.lineTo(a2.x - nx * off, a2.y - ny * off);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.moveTo(a1.x, a1.y);
        ctx.lineTo(a2.x, a2.y);
        ctx.stroke();
      }
    }

    // Active drag bond preview
    if (dragStartAtom && dragPos) {
      ctx.strokeStyle = "#0284c7";
      ctx.lineWidth = 2;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(dragStartAtom.x, dragStartAtom.y);
      ctx.lineTo(dragPos.x, dragPos.y);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // Draw atoms
    ctx.font = "bold 14px Segoe UI, Arial, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    for (const a of atoms) {
      const isHover = hoverAtom === a;
      if (isHover) {
        ctx.fillStyle = "rgba(2, 132, 199, 0.18)";
        ctx.beginPath();
        ctx.arc(a.x, a.y, 12, 0, Math.PI * 2);
        ctx.fill();
      }
      if (a.elem !== "C" || a.charge !== 0) {
        const isTwo = a.elem.length >= 2 || a.charge !== 0;
        ctx.fillStyle = "#ffffff";
        ctx.beginPath();
        ctx.arc(a.x, a.y, isTwo ? 11.8 : 9.8, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = ATOM_COLORS[a.elem] || "#0f2942";
        ctx.font = isTwo ? "bold 12.5px Segoe UI, Arial, sans-serif" : "bold 14px Segoe UI, Arial, sans-serif";
        let label = a.elem;
        if (a.charge === 1) label += "+";
        else if (a.charge === -1) label += "−";
        else if (a.charge > 1) label += `${a.charge}+`;
        else if (a.charge < -1) label += `${Math.abs(a.charge)}−`;
        ctx.fillText(label, a.x, a.y + 0.5);
      }
    }
  }

  let analyzeTimer = null;
  function scheduleAnalyze() {
    clearTimeout(analyzeTimer);
    analyzeTimer = setTimeout(analyzeCurrent, 220);
  }

  async function analyzeCurrent() {
    const mb = toMolblock();
    if (!mb) {
      lastParsed = null;
      smilesInput.value = "";
      propsEl.textContent = "Draw a molecule or paste SMILES to compute formula & MW.";
      return;
    }
    try {
      const parsed = await EOpenoteAPI.parseChem({ molblock: mb });
      if (parsed.valid) {
        lastParsed = parsed;
        smilesInput.value = parsed.canonical_smiles;
        propsEl.textContent = `${parsed.formula}   |   MW: ${parsed.mw.toFixed(2)}   |   Exact Mass: ${parsed.exact_mass.toFixed(4)}`;
      } else {
        lastParsed = null;
        propsEl.textContent = `⚠ ${parsed.error || "Invalid valence/structure"}`;
      }
    } catch (e) {
      propsEl.textContent = `⚠ ${e.message}`;
    }
  }

  function bondParamsFromTool() {
    if (tool === "bond-2") return [2, 0];
    if (tool === "bond-3") return [3, 0];
    if (tool === "bond-wedge") return [1, 1];
    if (tool === "bond-dash") return [1, 6];
    return [1, 0];
  }

  canvas.addEventListener("mousedown", (e) => {
    const pos = canvasCoords(e);
    const aHit = findAtomAt(pos.x, pos.y);
    const bHit = findBondAt(pos.x, pos.y);

    if (tool === "erase") {
      if (aHit) {
        snapshot();
        atoms = atoms.filter((a) => a.id !== aHit.id);
        bonds = bonds.filter((b) => b.a !== aHit.id && b.b !== aHit.id);
      } else if (bHit) {
        snapshot();
        bonds = bonds.filter((b) => b !== bHit);
      }
      render();
      scheduleAnalyze();
      return;
    }

    if (tool === "charge-plus" || tool === "charge-minus") {
      if (aHit) {
        snapshot();
        aHit.charge += tool === "charge-plus" ? 1 : -1;
        render();
        scheduleAnalyze();
      }
      return;
    }

    if (tool.startsWith("ring-")) {
      snapshot();
      const map = { "ring-benzene": [6, true], "ring-6": [6, false], "ring-5": [5, false], "ring-4": [4, false], "ring-3": [3, false] };
      const [n, arom] = map[tool];
      addRingAt(pos.x, pos.y, n, arom, aHit);
      render();
      scheduleAnalyze();
      return;
    }

    if (tool === "select") {
      if (aHit) {
        snapshot();
        movingAtom = aHit;
      }
      return;
    }

    // Bond tools
    if (tool.startsWith("bond-")) {
      if (bHit && !aHit) {
        snapshot();
        const [ord, st] = bondParamsFromTool();
        bHit.order = ord === 1 && st === 0 && bHit.order === 1 ? 2 : ord;
        bHit.stereo = st;
        render();
        scheduleAnalyze();
        return;
      }
      snapshot();
      if (aHit) {
        dragStartAtom = aHit;
        createdNewAtomOnDown = false;
      } else {
        const na = { id: nextAtomId++, elem: activeAtomElem, x: pos.x, y: pos.y, charge: 0 };
        atoms.push(na);
        dragStartAtom = na;
        createdNewAtomOnDown = true;
      }
      dragPos = pos;
      render();
    }
  });

  canvas.addEventListener("mousemove", (e) => {
    const pos = canvasCoords(e);
    hoverAtom = findAtomAt(pos.x, pos.y);
    hoverBond = hoverAtom ? null : findBondAt(pos.x, pos.y);

    if (movingAtom) {
      movingAtom.x = pos.x;
      movingAtom.y = pos.y;
      render();
      return;
    }
    if (dragStartAtom) {
      dragPos = pos;
    }
    render();
  });

  canvas.addEventListener("mouseup", (e) => {
    if (movingAtom) {
      movingAtom = null;
      scheduleAnalyze();
      return;
    }
    if (!dragStartAtom) return;
    const pos = canvasCoords(e);
    const dist = Math.hypot(pos.x - dragStartAtom.x, pos.y - dragStartAtom.y);
    const [ord, st] = bondParamsFromTool();

    if (dist < 12) {
      // Single click on empty canvas with a non-carbon element places a standalone atom (e.g. Pd, K, Cl)
      if (createdNewAtomOnDown && activeAtomElem !== "C") {
        // Keep the newly created standalone atom as-is
      } else if (dragStartAtom.elem !== activeAtomElem) {
        // Single click on an existing atom changes its element
        dragStartAtom.elem = activeAtomElem;
      } else {
        const angle = -Math.PI / 6;
        const nx = dragStartAtom.x + Math.cos(angle) * BOND_LEN;
        const ny = dragStartAtom.y + Math.sin(angle) * BOND_LEN;
        const nb = findAtomAt(nx, ny) || { id: nextAtomId++, elem: "C", x: nx, y: ny, charge: 0 };
        if (!atoms.includes(nb)) atoms.push(nb);
        addBondOrUpdate(dragStartAtom.id, nb.id, ord, st);
      }
    } else {
      const target = findAtomAt(pos.x, pos.y);
      if (target && target.id !== dragStartAtom.id) {
        addBondOrUpdate(dragStartAtom.id, target.id, ord, st);
      } else {
        // Snap bond to fixed length for crisp geometry
        const ang = Math.atan2(pos.y - dragStartAtom.y, pos.x - dragStartAtom.x);
        const snapped = Math.round(ang / (Math.PI / 6)) * (Math.PI / 6);
        const nx = dragStartAtom.x + Math.cos(snapped) * BOND_LEN;
        const ny = dragStartAtom.y + Math.sin(snapped) * BOND_LEN;
        const nb = { id: nextAtomId++, elem: "C", x: nx, y: ny, charge: 0 };
        atoms.push(nb);
        addBondOrUpdate(dragStartAtom.id, nb.id, ord, st);
      }
    }
    dragStartAtom = null;
    dragPos = null;
    createdNewAtomOnDown = false;
    render();
    scheduleAnalyze();
  });

  // Toolbar bindings
  document.querySelectorAll(".sketcher-toolbar .tool-btn[data-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".sketcher-toolbar .tool-btn[data-tool]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      tool = btn.dataset.tool;
    });
  });

  document.querySelectorAll("#atom-palette .atom-btn, #metal-palette .atom-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      setActiveAtom(btn.dataset.atom);
      showFormulaOverlay(null);
    });
  });

  if (document.getElementById("sketcher-set-atom")) {
    document.getElementById("sketcher-set-atom").addEventListener("click", () => {
      if (customAtomInput.value.trim()) {
        setActiveAtom(customAtomInput.value.trim());
        showFormulaOverlay(null);
      }
    });
    customAtomInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && customAtomInput.value.trim()) {
        setActiveAtom(customAtomInput.value.trim());
        showFormulaOverlay(null);
      }
    });
  }

  if (document.getElementById("sketcher-pt-toggle")) {
    buildPeriodicTable();
    document.getElementById("sketcher-pt-toggle").addEventListener("click", () => {
      ptDrawer.classList.toggle("hidden");
    });
  }

  if (document.getElementById("sketcher-draw-manually")) {
    document.getElementById("sketcher-draw-manually").addEventListener("click", () => {
      showFormulaOverlay(null);
      render();
    });
  }

  async function resolveQueryIntoEditor(q) {
    const clean = (q || "").trim();
    if (!clean) {
      propsEl.textContent = "⚠ Please enter a reagent name, formula, or catalyst (e.g. K2CO3, Pd(PPh3)4, Pd2(dba)3).";
      if (queryInput) queryInput.focus();
      return;
    }
    hideAutocompleteMenu();
    propsEl.textContent = `Resolving "${clean}"...`;
    try {
      const parsed = await EOpenoteAPI.resolveChem(clean);
      if (!parsed.valid) {
        propsEl.textContent = `⚠ ${parsed.error || "Not recognized"}`;
        return;
      }
      lastParsed = parsed;
      if (parsed.is_formula_only || !parsed.molblock) {
        atoms = [];
        bonds = [];
        render();
        smilesInput.value = parsed.canonical_smiles || "";
        showFormulaOverlay(parsed);
      } else {
        snapshot();
        showFormulaOverlay(null);
        loadMolblock(parsed.molblock);
        smilesInput.value = parsed.canonical_smiles || "";
      }
      propsEl.textContent = `${parsed.display_name ? parsed.display_name + "  |  " : ""}${parsed.formula || ""}   |   MW: ${parsed.mw != null ? Number(parsed.mw).toFixed(2) : "?"}${parsed.exact_mass != null ? "   |   Exact: " + Number(parsed.exact_mass).toFixed(4) : ""}`;
    } catch (err) {
      if (String(err.message || "").includes("404") || String(err.message || "").includes("Not Found")) {
        propsEl.textContent = "⚠ Backend is still running an older version — please close the old e-openote console window and double-click e-openote.lnk again.";
      } else {
        propsEl.textContent = `⚠ ${err.message}`;
      }
    }
  }

  const resolveBtn = document.getElementById("sketcher-resolve");
  if (resolveBtn && queryInput) {
    resolveBtn.addEventListener("click", () => resolveQueryIntoEditor(queryInput.value));
    queryInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        resolveQueryIntoEditor(queryInput.value);
      }
    });
    queryInput.addEventListener("input", async () => {
      const q = queryInput.value.trim();
      const menu = document.getElementById("autocomplete-menu");
      if (!menu) return;
      if (!q) {
        hideAutocompleteMenu();
        return;
      }
      try {
        const items = await EOpenoteAPI.searchReagents(q, "");
        if (!items.length) {
          hideAutocompleteMenu();
          return;
        }
        const rect = queryInput.getBoundingClientRect();
        menu.style.left = `${rect.left}px`;
        menu.style.top = `${rect.bottom + 2}px`;
        menu.innerHTML = "";
        items.slice(0, 12).forEach((it) => {
          const div = document.createElement("div");
          div.className = "ac-item";
          const tag = it.custom ? "★ " : "";
          const extras = [it.category, it.mw ? `MW ${it.mw}` : ""].filter(Boolean).join(" · ");
          div.innerHTML = `<span class="ac-name">${escapeHtml(tag + it.name)}</span><span class="ac-meta">${escapeHtml(extras)}</span>`;
          div.addEventListener("mousedown", (ev) => {
            ev.preventDefault();
            hideAutocompleteMenu();
            queryInput.value = it.name;
            resolveQueryIntoEditor(it.name);
          });
          menu.appendChild(div);
        });
        menu.classList.remove("hidden");
      } catch (_) {
        hideAutocompleteMenu();
      }
    });
  }

  modal.addEventListener("mousedown", (e) => {
    const menu = document.getElementById("autocomplete-menu");
    if (menu && e.target !== queryInput && !menu.contains(e.target)) {
      hideAutocompleteMenu();
    }
  });

  const saveLibBtn = document.getElementById("sketcher-save-lib");
  if (saveLibBtn) {
    saveLibBtn.addEventListener("click", async () => {
      if (!lastParsed && atoms.length) {
        await analyzeCurrent();
      }
      if (!lastParsed || !lastParsed.valid) {
        toast("Please draw a molecule or resolve a reagent/catalyst first.");
        return;
      }
      const defaultName = (queryInput && queryInput.value.trim()) || lastParsed.display_name || lastParsed.formula || "";
      const name = prompt("Name to save in your personal local library:", defaultName);
      if (!name || !name.trim()) return;
      try {
        await EOpenoteAPI.saveCustomReagent({
          name: name.trim(),
          category: lastParsed.category || (lastParsed.is_formula_only ? "catalyst" : "reagent"),
          role: lastParsed.role || (lastParsed.is_formula_only ? "catalyst" : "reagent"),
          smiles: lastParsed.canonical_smiles || "",
          formula: lastParsed.formula || "",
          mw: lastParsed.mw,
          density_g_ml: lastParsed.density_g_ml ?? null,
          molarity_m: lastParsed.molarity_m ?? null,
          purity_pct: lastParsed.purity_pct ?? 100,
          cas: lastParsed.cas || "",
        });
        toast(`★ Saved "${name.trim()}" to My Library!`);
      } catch (err) {
        toast(`Save failed: ${err.message}`);
      }
    });
  }

  document.getElementById("sketcher-undo").addEventListener("click", () => {
    if (!undoStack.length) return;
    redoStack.push(JSON.stringify({ atoms, bonds, nextAtomId }));
    restoreSnapshot(undoStack.pop());
  });
  document.getElementById("sketcher-redo").addEventListener("click", () => {
    if (!redoStack.length) return;
    undoStack.push(JSON.stringify({ atoms, bonds, nextAtomId }));
    restoreSnapshot(redoStack.pop());
  });
  document.getElementById("sketcher-clear").addEventListener("click", () => {
    snapshot();
    showFormulaOverlay(null);
    atoms = [];
    bonds = [];
    render();
    scheduleAnalyze();
  });

  async function loadSmilesIntoEditor(smi) {
    const clean = (smi || "").trim();
    if (!clean) return;
    const parsed = await EOpenoteAPI.parseChem({ smiles: clean });
    if (!parsed.valid) {
      propsEl.textContent = `⚠ ${parsed.error || "Invalid SMILES"}`;
      return;
    }
    snapshot();
    showFormulaOverlay(null);
    loadMolblock(parsed.molblock);
    lastParsed = parsed;
    smilesInput.value = parsed.canonical_smiles;
    propsEl.textContent = `${parsed.formula}   |   MW: ${parsed.mw.toFixed(2)}   |   Exact Mass: ${parsed.exact_mass.toFixed(4)}`;
  }

  document.getElementById("sketcher-load-smiles").addEventListener("click", () => loadSmilesIntoEditor(smilesInput.value));
  smilesInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadSmilesIntoEditor(smilesInput.value);
  });

  document.getElementById("sketcher-clean").addEventListener("click", async () => {
    if (smilesInput.value.trim()) {
      await loadSmilesIntoEditor(smilesInput.value);
    } else {
      await analyzeCurrent();
      if (lastParsed && lastParsed.molblock) loadMolblock(lastParsed.molblock);
    }
  });

  document.getElementById("sketcher-cdxml-input").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const res = await EOpenoteAPI.uploadCdxml(file);
      if (res.fragments && res.fragments.length) {
        snapshot();
        const frag = res.fragments[0];
        loadMolblock(frag.molblock);
        lastParsed = frag;
        smilesInput.value = frag.canonical_smiles;
        propsEl.textContent = `${frag.formula}   |   MW: ${frag.mw.toFixed(2)}   |   Exact Mass: ${frag.exact_mass.toFixed(4)}`;
      }
    } catch (err) {
      propsEl.textContent = `⚠ ${err.message}`;
    } finally {
      e.target.value = "";
    }
  });

  document.getElementById("sketcher-copy-smiles").addEventListener("click", () => {
    if (smilesInput.value) {
      navigator.clipboard.writeText(smilesInput.value).catch(() => {});
      toast("SMILES copied to clipboard.");
    }
  });

  function close() {
    hideAutocompleteMenu();
    modal.classList.add("hidden");
    onApplyCb = null;
  }

  document.getElementById("sketcher-close").addEventListener("click", close);
  document.getElementById("sketcher-cancel").addEventListener("click", close);
  modal.querySelector(".modal-backdrop").addEventListener("click", close);

  document.getElementById("sketcher-apply").addEventListener("click", async () => {
    if (!lastParsed && atoms.length) {
      await analyzeCurrent();
    }
    if (onApplyCb && lastParsed && lastParsed.valid) {
      if (lastParsed.canonical_smiles && lastParsed.svg) {
        StoichUI.cacheSvg(lastParsed.canonical_smiles, lastParsed.svg);
      }
      onApplyCb(lastParsed);
    }
    close();
  });

  async function open({ title = "2D Structure Sketcher", name = "", smiles = "", molblock = "", formula = "", mw = null, onApply }) {
    document.getElementById("sketcher-title").textContent = title;
    onApplyCb = onApply;
    undoStack = [];
    redoStack = [];
    atoms = [];
    bonds = [];
    lastParsed = null;
    smilesInput.value = smiles || "";
    if (queryInput) queryInput.value = name || "";
    showFormulaOverlay(null);
    if (ptDrawer) ptDrawer.classList.add("hidden");
    modal.classList.remove("hidden");

    if (molblock) {
      loadMolblock(molblock);
      await analyzeCurrent();
    } else if (smiles) {
      await loadSmilesIntoEditor(smiles);
    } else if (name || formula) {
      await resolveQueryIntoEditor(name || formula);
    } else {
      render();
      propsEl.textContent = "Type a name/formula/catalyst, paste SMILES, or draw directly on the canvas.";
    }
  }

  return { open };
})();
