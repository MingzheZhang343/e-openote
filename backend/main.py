"""FastAPI application for e-openote local chemistry ELN."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import chemistry, exporters, nmr_parser, reagent_db, storage, stoichiometry
from .models import (
    AttachmentCategory,
    ChemParseRequest,
    ChemResolveRequest,
    CustomReagentRequest,
    Experiment,
    ReactionSvgRequest,
    TLCSvgSaveRequest,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"

APP_VERSION = "1.0.4"
app = FastAPI(title="e-openote", version=APP_VERSION, description="Local-first personal Chemistry ELN")


@app.middleware("http")
async def disable_static_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.on_event("startup")
def on_startup() -> None:
    storage.seed_demo_experiments_if_empty()


@app.get("/", response_class=HTMLResponse)
def serve_index() -> HTMLResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.is_file():
        return HTMLResponse("<h1>e-openote</h1><p>Frontend not found.</p>", status_code=200)
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "app": "e-openote",
        "version": APP_VERSION,
        "data_dir": str(storage.get_data_dir()),
        "experiments_count": len(storage.list_experiments()),
        "reagents_count": len(reagent_db.all_reagents()),
    }


@app.get("/api/experiments")
def api_list_experiments() -> list[Experiment]:
    return storage.list_experiments()


@app.post("/api/experiments", status_code=201)
def api_create_experiment(exp: Experiment) -> Experiment:
    try:
        return storage.save_experiment(exp)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/experiments/{exp_id}")
def api_get_experiment(exp_id: str) -> Experiment:
    exp = storage.get_experiment(exp_id)
    if exp is None:
        raise HTTPException(status_code=404, detail=f"Experiment '{exp_id}' not found.")
    return exp


@app.put("/api/experiments/{exp_id}")
def api_update_experiment(exp_id: str, exp: Experiment) -> Experiment:
    existing = storage.get_experiment(exp_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Experiment '{exp_id}' not found.")
    exp.id = exp_id
    # Preserve attachment metadata from disk so client edits never drop uploaded files
    if not exp.attachments and existing.attachments:
        exp.attachments = existing.attachments
    try:
        return storage.save_experiment(exp)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/experiments/{exp_id}")
def api_delete_experiment(exp_id: str) -> dict:
    try:
        deleted = storage.delete_experiment(exp_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Experiment '{exp_id}' not found.")
    return {"deleted": True, "id": exp_id}


@app.post("/api/experiments/{exp_id}/duplicate", status_code=201)
def api_duplicate_experiment(exp_id: str) -> Experiment:
    dup = storage.duplicate_experiment(exp_id)
    if dup is None:
        raise HTTPException(status_code=404, detail=f"Experiment '{exp_id}' not found.")
    return dup


@app.post("/api/stoichiometry/calculate")
def api_calculate_stoichiometry(exp: Experiment) -> Experiment:
    return stoichiometry.recalculate_experiment(exp)


@app.get("/api/reagents")
def api_search_reagents(q: str = Query("", max_length=100), category: str = Query("", max_length=40)) -> list[dict]:
    return reagent_db.search_reagents(query=q, category=category)


@app.get("/api/reagents/custom")
def api_list_custom_reagents() -> list[dict]:
    return reagent_db.load_custom_reagents()


@app.post("/api/reagents/custom", status_code=201)
def api_save_custom_reagent(req: CustomReagentRequest) -> dict:
    try:
        return reagent_db.save_custom_reagent(req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/reagents/custom/{name}")
def api_delete_custom_reagent(name: str) -> dict:
    ok = reagent_db.delete_custom_reagent(name)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Custom reagent '{name}' not found.")
    return {"deleted": True, "name": name}


@app.post("/api/chem/parse")
def api_chem_parse(req: ChemParseRequest) -> dict:
    return chemistry.parse_structure(smiles=req.smiles, molblock=req.molblock, cdxml=req.cdxml)


@app.post("/api/chem/resolve")
def api_chem_resolve(req: ChemResolveRequest) -> dict:
    return chemistry.resolve_chemical_input(req.query)


@app.post("/api/chem/upload-cdxml")
async def api_upload_cdxml(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    text = raw.decode("utf-8", errors="replace")
    try:
        mols = chemistry.parse_cdxml_to_mols(text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not mols:
        raise HTTPException(status_code=400, detail="No valid molecular fragments found in CDXML file.")
    return {"count": len(mols), "fragments": mols}


@app.post("/api/chem/reaction-svg")
def api_reaction_svg(req: ReactionSvgRequest) -> Response:
    svg = chemistry.render_reaction_svg(
        reagent_smiles=req.reagent_smiles,
        product_smiles=req.product_smiles,
        top_text=req.top_text,
        bottom_text=req.bottom_text,
    )
    return Response(content=svg, media_type="image/svg+xml")


@app.get("/api/experiments/{exp_id}/export/cdxml")
def api_export_cdxml(exp_id: str) -> Response:
    exp = storage.get_experiment(exp_id)
    if exp is None:
        raise HTTPException(status_code=404, detail=f"Experiment '{exp_id}' not found.")
    cdxml_str = chemistry.export_experiment_cdxml(exp)
    return Response(
        content=cdxml_str,
        media_type="chemical/x-cdxml",
        headers={"Content-Disposition": f'attachment; filename="{exp.id}.cdxml"'},
    )


@app.get("/api/experiments/{exp_id}/export/pdf")
def api_export_pdf(exp_id: str) -> Response:
    exp = storage.get_experiment(exp_id)
    if exp is None:
        raise HTTPException(status_code=404, detail=f"Experiment '{exp_id}' not found.")
    pdf_bytes = exporters.export_experiment_pdf(exp)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{exp.id}_report.pdf"'},
    )


@app.post("/api/experiments/{exp_id}/tlc/{plate_id}/svg")
def api_save_tlc_svg(exp_id: str, plate_id: str, req: TLCSvgSaveRequest) -> dict:
    try:
        filename = storage.save_tlc_svg(exp_id, plate_id, req.svg)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if filename is None:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return {"saved": True, "filename": filename}


@app.post("/api/experiments/{exp_id}/attachments", status_code=201)
async def api_upload_attachment(
    exp_id: str,
    file: UploadFile = File(...),
    category: AttachmentCategory = Form("Other"),
    notes: str = Form(""),
) -> dict:
    content = await file.read()
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 100 MB limit.")
    try:
        meta = storage.save_attachment(
            exp_id=exp_id,
            original_name=file.filename or "upload.bin",
            content=content,
            category=category,
            notes=notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Experiment '{exp_id}' not found.")
    return meta.model_dump()


@app.get("/api/experiments/{exp_id}/attachments/{att_id}/file")
def api_get_attachment_file(exp_id: str, att_id: str, download: bool = False) -> FileResponse:
    found = storage.get_attachment_path(exp_id, att_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    meta, path = found
    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=str(path),
        media_type=meta.mime_type or "application/octet-stream",
        filename=meta.original_name,
        headers={"Content-Disposition": f'{disposition}; filename="{meta.original_name}"'},
    )


@app.get("/api/experiments/{exp_id}/attachments/{att_id}/nmr")
def api_get_attachment_nmr(exp_id: str, att_id: str) -> JSONResponse:
    found = storage.get_attachment_path(exp_id, att_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    meta, path = found
    if not meta.nmr_previewable:
        raise HTTPException(status_code=400, detail="Attachment format is not directly previewable as 1D NMR text/JCAMP-DX.")
    try:
        parsed = nmr_parser.parse_nmr_file(path)
        parsed["original_name"] = meta.original_name
        return JSONResponse(content=parsed)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse NMR file: {exc}") from exc


@app.post("/api/experiments/{exp_id}/attachments/{att_id}/open-local")
def api_open_attachment_local(exp_id: str, att_id: str) -> dict:
    found = storage.get_attachment_path(exp_id, att_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    meta, path = found
    if sys.platform == "win32" and hasattr(os, "startfile"):
        try:
            os.startfile(str(path))  # type: ignore[attr-defined]
            return {"opened": True, "filename": meta.original_name}
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not open locally: {exc}") from exc
    raise HTTPException(status_code=501, detail="Local app launch is only supported on Windows.")


@app.delete("/api/experiments/{exp_id}/attachments/{att_id}")
def api_delete_attachment(exp_id: str, att_id: str) -> dict:
    ok = storage.delete_attachment(exp_id, att_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    return {"deleted": True, "id": att_id}


@app.get("/api/export/excel")
def api_export_excel() -> Response:
    exps = storage.list_experiments()
    xlsx = exporters.export_master_excel(exps)
    return Response(
        content=xlsx,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="e-openote_Master_Log.xlsx"'},
    )


@app.get("/api/export/csv")
def api_export_csv() -> Response:
    exps = storage.list_experiments()
    csv_text = exporters.export_master_csv(exps)
    return Response(
        content=csv_text.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="e-openote_Master_Log.csv"'},
    )
