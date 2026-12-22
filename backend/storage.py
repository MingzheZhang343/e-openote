"""Local filesystem JSON storage and attachment manager for e-openote."""

from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

from .models import AttachmentCategory, AttachmentMeta, Experiment, new_uid, utc_now_iso
from .nmr_parser import is_nmr_previewable
from .stoichiometry import recalculate_experiment

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = PROJECT_ROOT / "examples"

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def get_data_dir() -> Path:
    env_dir = os.environ.get("E_OPENOTE_DATA_DIR")
    if env_dir:
        base = Path(env_dir).expanduser().resolve()
    else:
        base = (PROJECT_ROOT / "data" / "experiments").resolve()
    base.mkdir(parents=True, exist_ok=True)
    return base


def _sanitize_id(raw_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", (raw_id or "").strip())
    if not cleaned or not _SAFE_ID_RE.match(cleaned):
        raise ValueError(f"Invalid experiment ID: {raw_id!r}")
    return cleaned


def _sanitize_filename(name: str) -> str:
    base = Path(name or "file").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "file"


def _exp_dir(exp_id: str) -> Path:
    safe_id = _sanitize_id(exp_id)
    base = get_data_dir().resolve()
    target = (base / safe_id).resolve()
    if base not in target.parents:
        raise ValueError("Path traversal detected.")
    return target


def next_experiment_id() -> str:
    year = datetime.now().strftime("%Y")
    prefix = f"EXP-{year}-"
    max_num = 0
    for child in get_data_dir().iterdir():
        if child.is_dir() and child.name.startswith(prefix):
            suffix = child.name[len(prefix):]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"{prefix}{max_num + 1:03d}"


def list_experiments() -> list[Experiment]:
    items: list[Experiment] = []
    for child in get_data_dir().iterdir():
        if not child.is_dir():
            continue
        json_path = child / "experiment.json"
        if not json_path.is_file():
            continue
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            items.append(Experiment.model_validate(data))
        except Exception:
            continue
    items.sort(key=lambda e: (e.reaction_date or "", e.id), reverse=True)
    return items


def get_experiment(exp_id: str) -> Optional[Experiment]:
    try:
        folder = _exp_dir(exp_id)
    except ValueError:
        return None
    json_path = folder / "experiment.json"
    if not json_path.is_file():
        return None
    data = json.loads(json_path.read_text(encoding="utf-8"))
    return Experiment.model_validate(data)


def save_experiment(exp: Experiment) -> Experiment:
    if not exp.id or not exp.id.strip():
        exp.id = next_experiment_id()
    else:
        exp.id = _sanitize_id(exp.id)

    now = utc_now_iso()
    if not exp.created_at:
        exp.created_at = now
    exp.updated_at = now

    calc = recalculate_experiment(exp)
    folder = _exp_dir(calc.id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "attachments").mkdir(exist_ok=True)

    json_path = folder / "experiment.json"
    json_path.write_text(
        json.dumps(calc.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return calc


def delete_experiment(exp_id: str) -> bool:
    folder = _exp_dir(exp_id)
    if not folder.exists():
        return False
    shutil.rmtree(folder)
    return True


def duplicate_experiment(exp_id: str) -> Optional[Experiment]:
    orig = get_experiment(exp_id)
    if orig is None:
        return None
    dup = orig.model_copy(deep=True)
    dup.id = next_experiment_id()
    dup.title = f"{orig.title} (Copy)"
    dup.status = "planned"
    dup.created_at = utc_now_iso()
    dup.updated_at = dup.created_at
    dup.reaction_date = datetime.now().strftime("%Y-%m-%d")
    dup.attachments = []
    for p in dup.products:
        p.actual_mass_mg = None
        p.actual_mmol = None
        p.isolated_yield_pct = None
        p.nmr_yield_pct = None
        p.conversion_pct = None
        p.rsm_pct = None
        p.mass_balance_pct = None
    return save_experiment(dup)


def save_tlc_svg(exp_id: str, plate_id: str, svg_content: str) -> Optional[str]:
    exp = get_experiment(exp_id)
    if exp is None:
        return None
    folder = _exp_dir(exp_id)
    safe_plate = _sanitize_id(plate_id)
    filename = f"tlc_{safe_plate}.svg"
    (folder / filename).write_text(svg_content, encoding="utf-8")
    for plate in exp.tlc_plates:
        if plate.id == plate_id:
            plate.svg_filename = filename
            break
    save_experiment(exp)
    return filename


def save_attachment(
    exp_id: str,
    original_name: str,
    content: bytes,
    category: AttachmentCategory = "Other",
    notes: str = "",
) -> Optional[AttachmentMeta]:
    exp = get_experiment(exp_id)
    if exp is None:
        return None
    folder = _exp_dir(exp_id)
    att_dir = folder / "attachments"
    att_dir.mkdir(parents=True, exist_ok=True)

    safe_orig = _sanitize_filename(original_name)
    stored_name = f"{uuid4().hex[:6]}_{safe_orig}"
    target = (att_dir / stored_name).resolve()
    if att_dir.resolve() not in target.parents:
        raise ValueError("Invalid attachment path.")
    target.write_bytes(content)

    guessed_mime, _ = mimetypes.guess_type(safe_orig)
    meta = AttachmentMeta(
        id=new_uid("att"),
        filename=stored_name,
        original_name=Path(original_name).name or safe_orig,
        category=category,
        mime_type=guessed_mime or "application/octet-stream",
        size_bytes=len(content),
        uploaded_at=utc_now_iso(),
        notes=notes,
        nmr_previewable=is_nmr_previewable(safe_orig),
    )
    exp.attachments.append(meta)
    save_experiment(exp)
    return meta


def get_attachment_path(exp_id: str, att_id: str) -> Optional[tuple[AttachmentMeta, Path]]:
    exp = get_experiment(exp_id)
    if exp is None:
        return None
    att = next((a for a in exp.attachments if a.id == att_id), None)
    if att is None:
        return None
    att_dir = (_exp_dir(exp_id) / "attachments").resolve()
    target = (att_dir / att.filename).resolve()
    if att_dir not in target.parents or not target.is_file():
        return None
    return att, target


def delete_attachment(exp_id: str, att_id: str) -> bool:
    exp = get_experiment(exp_id)
    if exp is None:
        return False
    att = next((a for a in exp.attachments if a.id == att_id), None)
    if att is None:
        return False
    att_dir = (_exp_dir(exp_id) / "attachments").resolve()
    target = (att_dir / att.filename).resolve()
    if att_dir in target.parents and target.is_file():
        target.unlink()
    exp.attachments = [a for a in exp.attachments if a.id != att_id]
    save_experiment(exp)
    return True


def seed_demo_experiments_if_empty() -> None:
    """Populate two realistic demo experiments if the local data directory is empty."""
    if list_experiments():
        return

    demo_files = [
        ("demo_suzuki_coupling.json", "demo_1h_nmr_4methoxybiphenyl.csv"),
        ("demo_amide_coupling.json", None),
    ]
    for json_name, nmr_name in demo_files:
        src = EXAMPLES_DIR / json_name
        if not src.is_file():
            continue
        raw = json.loads(src.read_text(encoding="utf-8"))
        exp = Experiment.model_validate(raw)
        saved = save_experiment(exp)
        if nmr_name:
            nmr_src = EXAMPLES_DIR / nmr_name
            if nmr_src.is_file():
                save_attachment(
                    saved.id,
                    original_name="4-methoxybiphenyl_1H_CDCl3_400MHz.csv",
                    content=nmr_src.read_bytes(),
                    category="1H NMR",
                    notes="Demo 400 MHz 1H NMR in CDCl3 (synthetic reference spectrum).",
                )
