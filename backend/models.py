from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_uid(prefix: str = "item") -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


ReagentRole = Literal[
    "reactant",
    "reagent",
    "catalyst",
    "ligand",
    "base",
    "acid",
    "additive",
]

InputMode = Literal["equiv", "mmol", "mass_mg", "volume_ml"]
SolventMode = Literal["concentration", "ml_per_mmol", "fixed_ml"]
ExperimentStatus = Literal["planned", "running", "completed", "failed"]
AttachmentCategory = Literal[
    "1H NMR",
    "13C NMR",
    "2D NMR",
    "HRMS",
    "LC-MS",
    "GC-MS",
    "IR",
    "TLC Photo",
    "PDF",
    "Other",
]


class ReagentRow(BaseModel):
    id: str = Field(default_factory=lambda: new_uid("rg"))
    name: str = ""
    role: ReagentRole = "reagent"
    smiles: str = ""
    molblock: str = ""
    formula: str = ""
    mw: Optional[float] = None
    exact_mass: Optional[float] = None
    is_limiting: bool = False
    equiv: Optional[float] = None
    mmol: Optional[float] = None
    mass_mg: Optional[float] = None
    volume_ml: Optional[float] = None
    density_g_ml: Optional[float] = None
    molarity_m: Optional[float] = None
    purity_pct: float = 100.0
    cas: str = ""
    notes: str = ""
    input_mode: InputMode = "equiv"


class SolventRow(BaseModel):
    id: str = Field(default_factory=lambda: new_uid("sv"))
    name: str = ""
    smiles: str = ""
    mw: Optional[float] = None
    density_g_ml: Optional[float] = None
    mode: SolventMode = "concentration"
    target_concentration_m: Optional[float] = None
    ml_per_mmol: Optional[float] = None
    volume_ml: Optional[float] = None
    notes: str = ""


class ProductRow(BaseModel):
    id: str = Field(default_factory=lambda: new_uid("pr"))
    name: str = ""
    smiles: str = ""
    molblock: str = ""
    formula: str = ""
    mw: Optional[float] = None
    exact_mass: Optional[float] = None
    stoich_coeff: float = 1.0
    theoretical_mmol: Optional[float] = None
    theoretical_mass_mg: Optional[float] = None
    actual_mass_mg: Optional[float] = None
    actual_mmol: Optional[float] = None
    isolated_yield_pct: Optional[float] = None
    nmr_yield_pct: Optional[float] = None
    conversion_pct: Optional[float] = None
    rsm_pct: Optional[float] = None
    mass_balance_pct: Optional[float] = None
    notes: str = ""


class TLCSpot(BaseModel):
    id: str = Field(default_factory=lambda: new_uid("sp"))
    rf: float = Field(default=0.5, ge=0.0, le=1.0)
    label: str = ""
    radius: float = 1.0
    elongation: float = 1.0
    intensity: float = 0.85
    color: str = ""
    color_note: str = ""
    uv_active: bool = True
    stains: list[str] = Field(default_factory=list)


class TLCLane(BaseModel):
    id: str = Field(default_factory=lambda: new_uid("ln"))
    label: str = "Lane"
    spots: list[TLCSpot] = Field(default_factory=list)


class TLCPlate(BaseModel):
    id: str = Field(default_factory=lambda: new_uid("tlc"))
    title: str = "TLC Plate 1"
    timepoint: str = ""
    eluent: str = "PE : EA = 5 : 1"
    visualization: str = "UV254"
    notes: str = ""
    lanes: list[TLCLane] = Field(default_factory=list)
    svg_filename: str = ""


class AttachmentMeta(BaseModel):
    id: str = Field(default_factory=lambda: new_uid("att"))
    filename: str
    original_name: str
    category: AttachmentCategory = "Other"
    mime_type: str = "application/octet-stream"
    size_bytes: int = 0
    uploaded_at: str = Field(default_factory=utc_now_iso)
    notes: str = ""
    nmr_previewable: bool = False


class Experiment(BaseModel):
    id: str = ""
    title: str = "Untitled Reaction"
    project: str = "General"
    status: ExperimentStatus = "planned"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    reaction_date: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))
    temperature: str = "rt"
    duration: str = ""
    atmosphere: str = "N2"
    scale_mmol: Optional[float] = None
    total_solvent_ml: Optional[float] = None
    overall_concentration_m: Optional[float] = None
    tags: list[str] = Field(default_factory=list)
    reagents: list[ReagentRow] = Field(default_factory=list)
    solvents: list[SolventRow] = Field(default_factory=list)
    products: list[ProductRow] = Field(default_factory=list)
    procedure: str = ""
    workup: str = ""
    observations: str = ""
    conclusion: str = ""
    tlc_plates: list[TLCPlate] = Field(default_factory=list)
    attachments: list[AttachmentMeta] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ChemParseRequest(BaseModel):
    smiles: str = ""
    molblock: str = ""
    cdxml: str = ""


class ChemResolveRequest(BaseModel):
    query: str = ""


class CustomReagentRequest(BaseModel):
    name: str
    aliases: list[str] = Field(default_factory=list)
    category: str = "reagent"
    role: ReagentRole = "reagent"
    smiles: str = ""
    formula: str = ""
    mw: Optional[float] = None
    density_g_ml: Optional[float] = None
    molarity_m: Optional[float] = None
    purity_pct: float = 100.0
    cas: str = ""


class ReactionSvgRequest(BaseModel):
    reagent_smiles: list[str] = Field(default_factory=list)
    product_smiles: list[str] = Field(default_factory=list)
    top_text: str = ""
    bottom_text: str = ""


class TLCSvgSaveRequest(BaseModel):
    svg: str
