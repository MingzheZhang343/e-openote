# e-openote

**100% Local-First Personal Chemistry Electronic Lab Notebook (ELN)**  
**纯本地、离线可用的个人有机化学电子实验记录本（Signals Notebook 轻量平替）**

> Built for organic chemistry PhD students and bench chemists who want structured, AI-ready experimental records **without** cloud lock-in, Docker, ChemDraw, or MestReNova installed on every laptop.

---

## Core Features / 核心功能

1. **Auto-Calculating Stoichiometry Table (Signals-Style)**
   - Mark any row as the **limiting reagent** (`1.0 equiv`).
   - Edit `equiv`, `mmol`, `mass (mg)`, `volume (mL / µL)`, `density (g/mL)`, `molarity (M)`, or `purity (%)` — all linked values recalculate instantly.
   - Built-in library of **290+ common organic solvents, bases, catalysts, ligands, acids, coupling reagents, and metal complexes** with instant autocomplete, plus a personal local custom library (`data/custom_reagents.json`).
   - **Solvent volume auto-calc** by target concentration (`M`), `mL/mmol`, or fixed volume (`mL`).
   - Auto-calculates **theoretical mass, isolated yield %, NMR yield %, and mass balance %**, with automatic warnings for yield `>105%` or mass balance `<70%`.

2. **100% Offline 2D Structure Sketcher + RDKit + ChemDraw `.cdxml` I/O**
   - Built-in HTML5 Canvas molecule sketcher (single/double/triple/wedge/dash bonds, benzene & ring stamps, heteroatoms, charges, undo/redo, RDKit 2D cleanup).
   - Paste SMILES or import ChemDraw `.cdxml` files; auto-computes formula, MW, Exact Mass, and ACS-1996 SVG reaction schemes.
   - Export any experiment's reaction scheme back to a valid `.cdxml` file.

3. **Interactive TLC Studio**
   - Multi-plate tabs, customizable lanes (SM / Co-spot / Rxn / Fractions), click-to-add spots, **drag vertically for live `Rf` calculation**.
   - Realistic visualization themes: `UV 254 nm`, `UV 365 nm`, `CAM (Hanessian's Stain)`, `p-Anisaldehyde Stain`, `KMnO₄`, `PMA`, `Vanillin`, `Ninhydrin`, `I₂`.
   - Per-spot color selection (preset swatches + custom color picker + `Auto` reset) and free-text color notes (`color_note`).
   - Save `.svg` snapshots directly inside each experiment folder.

4. **Lab Notebook & Interactive 1D NMR Viewer**
   - Structured sections for Procedure, Workup & Purification, Observations, and Conclusion.
   - Drag-and-drop analytical files (`.csv`, `.txt`, `.jdx`, `.dx`, `.pdf`, `.png`, `.mnova`, `.zip`).
   - Built-in offline **1D NMR spectrum viewer** with right-to-left ppm axis, wheel zoom, pan, `Shift+drag` integration, auto peak-picking threshold slider, and one-click peak list copy.
   - One-click **Open Local** button to launch `.mnova` or raw data in your installed desktop software when available.

5. **AI-Ready Data Storage & Exports**
   - Every experiment lives in a clean local folder:
     ```text
     data/experiments/EXP-2026-001/
     ├── experiment.json    # Structured JSON (SMILES + stoichiometry + conditions)
     ├── tlc_*.svg          # Saved TLC plate snapshots
     └── attachments/       # NMR spectra, PDFs, .mnova, images
     ```
   - Export all experiments to a styled multi-sheet **Excel `Master_Log.xlsx`** (`Master_Log` + `Stoichiometry_Details`) or **CSV** ready for `pandas` / Bayesian optimization (`EDBO+`).
   - Export individual experiments as printable **PDF lab reports** including component **SMILES**, a full-width **Reaction SMILES** block (`reactants>agents>products`), and TLC spot color notes for AI readability.

---

## Quick Start / 快速启动

**Requirements:** Python 3.10+ (No Node.js, no Docker, no internet required after install)

```bash
cd e-openote
pip install -r requirements.txt
python run.py
```

Open your browser at **http://127.0.0.1:8000** (opens automatically unless `--no-browser` is passed).

On first launch, two demo experiments are automatically seeded from `examples/`:
- `EXP-2026-001`: Suzuki-Miyaura coupling of 4-bromoanisole (with TLC plates & demo 400 MHz `¹H NMR`)
- `EXP-2026-002`: HATU-mediated amidation of benzoic acid

---

## Running Tests / 运行测试

```bash
python -m unittest discover -s tests -v
```

---

## Data Privacy / 数据安全

- Real experimental data inside `data/experiments/` is **git-ignored by default** via `.gitignore`.
- Never commit unpublished reaction data or proprietary structures to a public GitHub repository. Only `examples/` ships demo fixtures.

---

## Architecture / 技术栈

- **Backend:** FastAPI + Pydantic v2 + RDKit + NumPy + openpyxl + ReportLab
- **Frontend:** Vanilla HTML/CSS/JS (zero build step, zero CDN dependencies)
- **Storage:** Local JSON + flat attachment directories (future-proof & Git/backup friendly)

## Disclaimer & Trademarks / 免责声明与商标说明

- `e-openote` is an independent open-source project and is **not** affiliated with, sponsored by, or endorsed by Revvity (Signals Notebook, ChemDraw), Mestrelab Research (MestReNova), or any other third-party trademark owners. All product names and trademarks belong to their respective owners and are referenced solely for comparison or file-format interoperability.
- This software is provided **"AS IS"**, without warranty of any kind. Users are responsible for backing up their local `data/` directory and complying with their institution's data-handling and confidentiality policies.

## License

MIT License — see [LICENSE](LICENSE).
