"""RDKit structure parsing, organometallic-safe drawing, formula parser, unified resolver, and CDXML I/O."""

from __future__ import annotations

import html
import math
import re
from typing import Optional
from xml.etree import ElementTree as ET

from rdkit import Chem
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors
from rdkit.Chem.Draw import rdMolDraw2D

from . import reagent_db
from .models import Experiment

# ChemDraw ACS-1996 average bond length in points
CDXML_BOND_LEN_PT = 14.4

_PT = Chem.GetPeriodicTable()
_VALID_ELEMENTS: set[str] = {_PT.GetElementSymbol(z) for z in range(1, 119)}

_SUBSCRIPT_MAP = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")

# Common organic/organometallic ligand & substituent abbreviations
_ABBREV_FORMULAS: dict[str, str] = {
    "Me": "CH3",
    "Et": "C2H5",
    "Pr": "C3H7",
    "nPr": "C3H7",
    "iPr": "C3H7",
    "Bu": "C4H9",
    "nBu": "C4H9",
    "iBu": "C4H9",
    "sBu": "C4H9",
    "tBu": "C4H9",
    "Ph": "C6H5",
    "Bn": "C7H7",
    "Cy": "C6H11",
    "Mes": "C9H11",
    "Ac": "C2H3O",
    "OAc": "C2H3O2",
    "Piv": "C5H9O",
    "OPiv": "C5H9O2",
    "OTf": "CF3O3S",
    "OMs": "CH3O3S",
    "OTs": "C7H7O3S",
    "NTf2": "C2F6NO4S2",
    "TFA": "C2F3O2",
    "OTFA": "C2F3O2",
    "Boc": "C5H9O2",
    "PPh3": "C18H15P",
    "PCy3": "C18H33P",
    "dba": "C17H14O",
    "cod": "C8H12",
    "nbd": "C7H8",
    "dppf": "C34H28FeP2",
    "dppp": "C27H26P2",
    "dppe": "C26H24P2",
    "dppb": "C28H28P2",
    "dme": "C4H10O2",
    "glyme": "C4H10O2",
    "bpy": "C10H8N2",
    "dtbbpy": "C18H24N2",
    "acac": "C5H7O2",
    "Cp*": "C10H15",
    "Cp": "C5H5",
    "THF": "C4H8O",
    "Py": "C5H5N",
    "OEt2": "C4H10O",
    "Et2O": "C4H10O",
    "MeCN": "C2H3N",
    "DCM": "CH2Cl2",
    "allyl": "C3H5",
    "ppy": "C11H8N",
    "cymene": "C10H14",
}

_ABBREV_KEYS_SORTED = sorted(_ABBREV_FORMULAS.keys(), key=len, reverse=True)

_METAL_AND_SALT_RE = re.compile(
    r"(?:Pd|Pt|Ni|Cu|Co|Mn|Fe|Ru|Rh|Ir|Ag|Au|Zn|Cd|Hg|Cr|Mo|W|V|Ti|Zr|Hf|"
    r"Sc|Y|La|Ce|Yb|Sm|In|Ga|Bi|Sn|Pb|Mg|Ca|Ba|Li|Na|K|Rb|Cs|Al|Be|Si|"
    r"OAc|OTf|OMs|OTs|OPiv|NTf2|PPh3|PCy3|dba|cod|nbd|dppf|dppp|dppe|dme|glyme|"
    r"bpy|dtbbpy|acac|Cp\*|ppy|cymene|·)"
)


def _format_subscripts(text: str) -> str:
    return (text or "").translate(_SUBSCRIPT_MAP)


def formula_badge_svg(display_text: str, formula: str = "", width: int = 240, height: int = 120) -> str:
    """Render a crisp ChemDraw-style SVG label for inorganic salts & organometallic complexes."""
    label = _format_subscripts(display_text or formula or "?")
    sub = _format_subscripts(formula) if formula and formula.replace(" ", "") != (display_text or "").replace(" ", "") else ""
    font_size = 22 if len(label) <= 10 else 17 if len(label) <= 16 else 13
    cy = height / 2 - (7 if sub else 0)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect x="6" y="6" width="{width - 12}" height="{height - 12}" rx="8" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.4" stroke-dasharray="5 3"/>',
        f'<text x="{width / 2}" y="{cy + 6:.1f}" text-anchor="middle" font-family="Segoe UI, Helvetica Neue, Arial, sans-serif" '
        f'font-size="{font_size}" font-weight="700" fill="#0f2942">{html.escape(label)}</text>',
    ]
    if sub:
        parts.append(
            f'<text x="{width / 2}" y="{cy + 27:.1f}" text-anchor="middle" font-family="Consolas, monospace" '
            f'font-size="11" fill="#64748b">{html.escape(sub)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _merge_counts(target: dict[str, int], src: dict[str, int], mult: int = 1) -> None:
    for elem, cnt in src.items():
        target[elem] = target.get(elem, 0) + cnt * mult


def _parse_formula_segment(seg: str) -> Optional[dict[str, int]]:
    """Recursively parse a chemical formula segment supporting (), [], and abbreviations."""
    if not seg:
        return {}
    stack: list[dict[str, int]] = [{}]
    i = 0
    n = len(seg)

    while i < n:
        ch = seg[i]
        if ch in " \t":
            i += 1
            continue
        if ch in "([":
            stack.append({})
            i += 1
            continue
        if ch in ")]":
            if len(stack) == 1:
                return None
            i += 1
            num_start = i
            while i < n and seg[i].isdigit():
                i += 1
            mult = int(seg[num_start:i]) if i > num_start else 1
            group = stack.pop()
            _merge_counts(stack[-1], group, mult)
            continue

        # Try known abbreviations first (longest match)
        matched_abbrev = None
        for abbr in _ABBREV_KEYS_SORTED:
            if seg.startswith(abbr, i):
                end_pos = i + len(abbr)
                # Avoid matching 'P' inside 'Pd' or 'Pr' wrongly; abbreviations followed by lowercase belong to longer token
                if end_pos < n and seg[end_pos].islower() and abbr not in ("tBu", "nBu", "iBu", "nPr", "iPr"):
                    continue
                matched_abbrev = abbr
                break

        if matched_abbrev is not None:
            sub_counts = _parse_formula_segment(_ABBREV_FORMULAS[matched_abbrev])
            if sub_counts is None:
                return None
            i += len(matched_abbrev)
            num_start = i
            while i < n and seg[i].isdigit():
                i += 1
            mult = int(seg[num_start:i]) if i > num_start else 1
            _merge_counts(stack[-1], sub_counts, mult)
            continue

        # Standard IUPAC element symbol (1 uppercase + optional 1 lowercase)
        if ch.isupper():
            elem = ch
            i += 1
            if i < n and seg[i].islower():
                elem_try = elem + seg[i]
                if elem_try in _VALID_ELEMENTS:
                    elem = elem_try
                    i += 1
            if elem not in _VALID_ELEMENTS:
                return None
            num_start = i
            while i < n and seg[i].isdigit():
                i += 1
            mult = int(seg[num_start:i]) if i > num_start else 1
            stack[-1][elem] = stack[-1].get(elem, 0) + mult
            continue

        return None

    if len(stack) != 1:
        return None
    return stack[0]


def _hill_formula(counts: dict[str, int]) -> str:
    def fmt(el: str) -> str:
        c = counts[el]
        return el if c == 1 else f"{el}{c}"

    parts: list[str] = []
    if "C" in counts:
        parts.append(fmt("C"))
        if "H" in counts:
            parts.append(fmt("H"))
        for el in sorted(counts.keys()):
            if el not in ("C", "H"):
                parts.append(fmt(el))
    else:
        for el in sorted(counts.keys()):
            parts.append(fmt(el))
    return "".join(parts)


def parse_chemical_formula(formula_str: str) -> Optional[dict]:
    """Parse chemical formula or ligand complex (e.g. K2CO3, Pd2(dba)3, NiCl2(dme), FeCl3·6H2O)."""
    raw = (formula_str or "").strip()
    if not raw:
        return None
    # Reject obvious reaction/SMILES noise
    if any(c in raw for c in ("=", "#", "/", "\\")):
        return None
    # Normalize unicode subscripts to ASCII digits
    norm = raw.translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))
    # Split hydrates / adducts on · . *
    segments = [s.strip() for s in re.split(r"[·.*]", norm) if s.strip()]
    if not segments:
        return None

    total: dict[str, int] = {}
    for seg in segments:
        # Optional leading stoichiometric integer (e.g. 6H2O)
        m = re.match(r"^(\d+)(.*)$", seg)
        if m:
            mult = int(m.group(1))
            rest = m.group(2).strip()
        else:
            mult = 1
            rest = seg
        if not rest or rest.lower() == "xh2o":
            continue
        seg_counts = _parse_formula_segment(rest)
        if not seg_counts:
            return None
        _merge_counts(total, seg_counts, mult)

    if not total:
        return None

    mw = 0.0
    exact_mass = 0.0
    for elem, cnt in total.items():
        z = _PT.GetAtomicNumber(elem)
        mw += _PT.GetAtomicWeight(z) * cnt
        exact_mass += _PT.GetMostCommonIsotopeMass(z) * cnt

    hill = _hill_formula(total)
    return {
        "formula": hill,
        "mw": round(mw, 4),
        "exact_mass": round(exact_mass, 4),
        "counts": total,
    }


def _strip_svg_wrapper(svg: str) -> tuple[str, float, float]:
    w_match = re.search(r"width='([0-9.]+)(?:px)?'|width=\"([0-9.]+)(?:px)?\"", svg)
    h_match = re.search(r"height='([0-9.]+)(?:px)?'|height=\"([0-9.]+)(?:px)?\"", svg)
    w = float(w_match.group(1) or w_match.group(2)) if w_match else 220.0
    h = float(h_match.group(1) or h_match.group(2)) if h_match else 140.0
    inner = re.sub(r"<\?xml[^>]*\?>", "", svg)
    inner = re.sub(r"<!DOCTYPE[^>]*>", "", inner)
    inner = re.sub(r"<svg[^>]*>", "", inner, count=1)
    inner = re.sub(r"</svg>\s*$", "", inner, count=1)
    inner = re.sub(r"<rect[^>]*style='[^']*fill:#FFFFFF[^']*'[^>]*/>\s*", "", inner, count=1)
    return inner.strip(), w, h


def _ensure_2d_coords(mol: Chem.Mol) -> Chem.Mol:
    mol_copy = Chem.Mol(mol)
    if mol_copy.GetNumConformers() == 0:
        AllChem.Compute2DCoords(mol_copy)
    return mol_copy


def _soft_sanitize(mol: Optional[Chem.Mol]) -> Optional[Chem.Mol]:
    if mol is None:
        return None
    try:
        Chem.SanitizeMol(mol)
        return mol
    except Exception:
        try:
            Chem.SanitizeMol(
                mol,
                sanitizeOps=Chem.SanitizeFlags.SANITIZE_ALL ^ Chem.SanitizeFlags.SANITIZE_PROPERTIES,
            )
            mol.UpdatePropertyCache(strict=False)
            return mol
        except Exception:
            try:
                mol.UpdatePropertyCache(strict=False)
                return mol
            except Exception:
                return None


def _mol_from_smiles_flexible(smiles: str) -> Optional[Chem.Mol]:
    s = (smiles or "").strip()
    if not s:
        return None
    mol = Chem.MolFromSmiles(s, sanitize=True)
    if mol is not None:
        return mol
    mol = Chem.MolFromSmiles(s, sanitize=False)
    return _soft_sanitize(mol)


def _mol_from_molblock_flexible(molblock: str) -> Optional[Chem.Mol]:
    mb = (molblock or "")
    if not mb.strip():
        return None
    mol = Chem.MolFromMolBlock(mb, sanitize=True, removeHs=True)
    if mol is not None:
        return mol
    mol = Chem.MolFromMolBlock(mb, sanitize=False, removeHs=True)
    return _soft_sanitize(mol)


def mol_to_acs_svg(mol: Chem.Mol, width: int = 300, height: int = 200) -> str:
    """Render an RDKit Mol to ACS-1996 SVG, safely falling back to a formula badge for exotic complexes."""
    try:
        draw_mol = _ensure_2d_coords(mol)
        try:
            draw_mol = rdMolDraw2D.PrepareMolForDrawing(draw_mol)
        except Exception:
            draw_mol = _ensure_2d_coords(mol)

        drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
        opts = drawer.drawOptions()
        if hasattr(rdMolDraw2D, "SetACS1996Mode"):
            try:
                rdMolDraw2D.SetACS1996Mode(opts, 0.35)
            except Exception:
                pass
        opts.clearBackground = False
        opts.bondLineWidth = 1.6
        opts.padding = 0.08
        drawer.DrawMolecule(draw_mol)
        drawer.FinishDrawing()
        return drawer.GetDrawingText()
    except Exception:
        try:
            formula = rdMolDescriptors.CalcMolFormula(mol)
        except Exception:
            formula = "Complex"
        return formula_badge_svg(formula, width=width, height=height)


def _mol_summary_dict(mol: Chem.Mol, include_svg: bool = True) -> dict:
    mol_2d = _ensure_2d_coords(mol)
    try:
        canonical_smiles = Chem.MolToSmiles(mol, isomericSmiles=True)
    except Exception:
        canonical_smiles = ""
    try:
        formula = rdMolDescriptors.CalcMolFormula(mol)
    except Exception:
        counts: dict[str, int] = {}
        for a in mol.GetAtoms():
            sym = a.GetSymbol()
            counts[sym] = counts.get(sym, 0) + 1
            nh = a.GetTotalNumHs()
            if nh:
                counts["H"] = counts.get("H", 0) + nh
        formula = _hill_formula(counts)
    mw = round(Descriptors.MolWt(mol), 4)
    try:
        exact_mass = round(Descriptors.ExactMolWt(mol), 4)
    except Exception:
        exact_mass = mw
    try:
        molblock = Chem.MolToMolBlock(mol_2d)
    except Exception:
        molblock = ""
    svg = mol_to_acs_svg(mol_2d) if include_svg else ""
    return {
        "valid": True,
        "canonical_smiles": canonical_smiles,
        "formula": formula,
        "mw": mw,
        "exact_mass": exact_mass,
        "molblock": molblock,
        "svg": svg,
        "is_formula_only": False,
        "error": "",
    }


def _parse_single_fragment_to_mol(frag_elem: ET.Element) -> Optional[Chem.Mol]:
    rw = Chem.RWMol()
    id_to_idx: dict[str, int] = {}
    coords: dict[int, tuple[float, float]] = {}

    for node in frag_elem.findall("n"):
        nid = node.attrib.get("id", "")
        node_type = node.attrib.get("NodeType", "Unspecified")
        if node_type in ("Fragment", "Nickname", "GenericNickname"):
            continue
        elem_num_str = node.attrib.get("Element", "6")
        try:
            elem_num = int(elem_num_str)
        except ValueError:
            elem_num = 6
        atom = Chem.Atom(elem_num)
        charge_str = node.attrib.get("Charge")
        if charge_str:
            try:
                atom.SetFormalCharge(int(charge_str))
            except ValueError:
                pass
        isotope_str = node.attrib.get("Isotope")
        if isotope_str:
            try:
                atom.SetIsotope(int(isotope_str))
            except ValueError:
                pass
        idx = rw.AddAtom(atom)
        id_to_idx[nid] = idx
        pos = node.attrib.get("p", "")
        if pos:
            parts = pos.strip().split()
            if len(parts) >= 2:
                try:
                    coords[idx] = (
                        float(parts[0]) / CDXML_BOND_LEN_PT * 1.5,
                        -float(parts[1]) / CDXML_BOND_LEN_PT * 1.5,
                    )
                except ValueError:
                    pass

    if rw.GetNumAtoms() == 0:
        return None

    for bond in frag_elem.findall("b"):
        b_id = bond.attrib.get("B", "")
        e_id = bond.attrib.get("E", "")
        if b_id not in id_to_idx or e_id not in id_to_idx:
            continue
        a1 = id_to_idx[b_id]
        a2 = id_to_idx[e_id]
        if rw.GetBondBetweenAtoms(a1, a2) is not None:
            continue
        order_str = bond.attrib.get("Order", "1")
        if order_str == "2":
            btype = Chem.BondType.DOUBLE
        elif order_str == "3":
            btype = Chem.BondType.TRIPLE
        elif order_str == "1.5":
            btype = Chem.BondType.AROMATIC
        else:
            btype = Chem.BondType.SINGLE
        bidx = rw.AddBond(a1, a2, btype) - 1
        display = bond.attrib.get("Display", "")
        if display == "WedgeBegin":
            rw.GetBondWithIdx(bidx).SetBondDir(Chem.BondDir.BEGINWEDGE)
        elif display == "WedgedHashBegin":
            rw.GetBondWithIdx(bidx).SetBondDir(Chem.BondDir.BEGINDASH)

    mol = rw.GetMol()
    if len(coords) == mol.GetNumAtoms():
        conf = Chem.Conformer(mol.GetNumAtoms())
        for idx, (x, y) in coords.items():
            conf.SetAtomPosition(idx, (x, y, 0.0))
        mol.AddConformer(conf, assignId=True)
    else:
        AllChem.Compute2DCoords(mol)

    return _soft_sanitize(mol)


def parse_cdxml_to_mols(cdxml_text: str) -> list[dict]:
    if not cdxml_text or not cdxml_text.strip():
        return []
    try:
        root = ET.fromstring(cdxml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid CDXML XML: {exc}") from exc

    results: list[dict] = []
    pages = root.findall(".//page")
    fragments: list[ET.Element] = []
    if pages:
        for page in pages:
            for child in page:
                if child.tag == "fragment":
                    fragments.append(child)
    if not fragments:
        fragments = root.findall(".//fragment")

    for frag in fragments:
        mol = _parse_single_fragment_to_mol(frag)
        if mol is not None:
            results.append(_mol_summary_dict(mol))
    return results


def parse_structure(smiles: str = "", molblock: str = "", cdxml: str = "") -> dict:
    """Parse SMILES, V2000/V3000 Molblock (organometallic-friendly), or CDXML."""
    mol: Optional[Chem.Mol] = None
    try:
        if cdxml and cdxml.strip():
            mols = parse_cdxml_to_mols(cdxml)
            if not mols:
                return {"valid": False, "error": "No valid molecular fragments found in CDXML."}
            return mols[0]
        if molblock and molblock.strip():
            mol = _mol_from_molblock_flexible(molblock)
        elif smiles and smiles.strip():
            mol = _mol_from_smiles_flexible(smiles)
        else:
            return {"valid": False, "error": "No SMILES, Molblock, or CDXML provided."}
    except Exception as exc:
        return {"valid": False, "error": f"Failed to parse structure: {exc}"}

    if mol is None:
        return {"valid": False, "error": "Could not parse a valid chemical structure."}

    return _mol_summary_dict(mol)


def resolve_chemical_input(query: str) -> dict:
    """Unified resolver: Built-in/custom library -> SMILES -> Formula/metal-complex parser."""
    raw = (query or "").strip()
    if not raw:
        return {"valid": False, "error": "Please enter a reagent name, formula, or SMILES."}

    # 1. Exact/alias match in custom + built-in reagent library (~270 entries)
    entry = reagent_db.find_exact_reagent(raw)
    if entry is not None:
        extras = {
            "source": "library",
            "display_name": entry["name"],
            "role": entry.get("role", "reagent"),
            "category": entry.get("category", "reagent"),
            "density_g_ml": entry.get("density_g_ml"),
            "molarity_m": entry.get("molarity_m"),
            "purity_pct": entry.get("purity_pct", 100.0),
            "cas": entry.get("cas", ""),
        }
        smi = entry.get("smiles") or ""
        if smi:
            mol = _mol_from_smiles_flexible(smi)
            if mol is not None:
                res = _mol_summary_dict(mol)
                if entry.get("mw"):
                    res["mw"] = entry["mw"]
                if entry.get("formula"):
                    res["formula"] = entry["formula"]
                res.update(extras)
                return res

        # Formula-only complex/salt from library (e.g. Pd2(dba)3, XPhos Pd G3, [Ir(ppy)2(dtbbpy)]PF6)
        f_info = parse_chemical_formula(entry.get("formula") or entry["name"])
        formula = entry.get("formula") or (f_info["formula"] if f_info else "")
        mw = entry.get("mw") if entry.get("mw") is not None else (f_info["mw"] if f_info else None)
        exact_mass = f_info["exact_mass"] if f_info else mw
        return {
            "valid": True,
            "canonical_smiles": "",
            "formula": formula,
            "mw": mw,
            "exact_mass": exact_mass,
            "molblock": "",
            "svg": formula_badge_svg(entry["name"], formula),
            "is_formula_only": True,
            "error": "",
            **extras,
        }

    # 2. Check if query looks like an inorganic salt / metal complex / hydrate / ligand formula
    looks_like_smiles = raw.startswith("[") and ("(" in raw or "c1" in raw or "=" in raw)
    if not looks_like_smiles and _METAL_AND_SALT_RE.search(raw) and ("·" in raw or not re.search(r"[cnopsb]\d", raw)):
        f_info = parse_chemical_formula(raw)
        if f_info is not None:
            return {
                "valid": True,
                "source": "formula",
                "display_name": raw,
                "canonical_smiles": "",
                "formula": f_info["formula"],
                "mw": f_info["mw"],
                "exact_mass": f_info["exact_mass"],
                "molblock": "",
                "svg": formula_badge_svg(raw, f_info["formula"]),
                "is_formula_only": True,
                "error": "",
            }

    # 3. Try RDKit SMILES parse (flexible)
    mol = _mol_from_smiles_flexible(raw)
    if mol is not None:
        res = _mol_summary_dict(mol)
        res["source"] = "smiles"
        res["display_name"] = ""
        return res

    # 4. Fallback to recursive formula parser
    f_info = parse_chemical_formula(raw)
    if f_info is not None:
        return {
            "valid": True,
            "source": "formula",
            "display_name": raw,
            "canonical_smiles": "",
            "formula": f_info["formula"],
            "mw": f_info["mw"],
            "exact_mass": f_info["exact_mass"],
            "molblock": "",
            "svg": formula_badge_svg(raw, f_info["formula"]),
            "is_formula_only": True,
            "error": "",
        }

    return {
        "valid": False,
        "error": f"Could not recognize '{raw}' as a reagent name, SMILES, or chemical formula.",
    }


def render_reaction_svg(
    reagent_smiles: list[str],
    product_smiles: list[str],
    top_text: str = "",
    bottom_text: str = "",
) -> str:
    cell_w, cell_h = 185, 130
    plus_w = 26
    arrow_w = 175
    pad_x = 18
    pad_y = 24

    def parse_valid(smi_list: list[str]) -> list[Chem.Mol]:
        out: list[Chem.Mol] = []
        for s in smi_list:
            if not s or not s.strip():
                continue
            m = _mol_from_smiles_flexible(s.strip())
            if m is not None:
                out.append(m)
        return out

    lhs_mols = parse_valid(reagent_smiles)
    rhs_mols = parse_valid(product_smiles)

    if not lhs_mols and not rhs_mols:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 150" width="100%" height="150">'
            '<rect width="760" height="150" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-dasharray="6 4"/>'
            '<text x="380" y="80" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
            'font-size="13" fill="#64748b">Add reactant / product SMILES or draw structures to preview the reaction scheme</text>'
            "</svg>"
        )

    lhs_width = len(lhs_mols) * cell_w + max(0, len(lhs_mols) - 1) * plus_w if lhs_mols else cell_w
    rhs_width = len(rhs_mols) * cell_w + max(0, len(rhs_mols) - 1) * plus_w if rhs_mols else cell_w
    total_w = max(680, pad_x * 2 + lhs_width + arrow_w + rhs_width)
    total_h = cell_h + pad_y * 2 + 12

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} {total_h}" width="100%" height="{total_h}">',
        "<style>"
        ".rxn-text{font-family:Segoe UI,Helvetica Neue,Arial,sans-serif;fill:#1e293b;}"
        ".rxn-cond{font-family:Segoe UI,Helvetica Neue,Arial,sans-serif;font-size:11.5px;fill:#334155;font-weight:500;}"
        ".rxn-plus{font-family:Segoe UI,Arial,sans-serif;font-size:20px;fill:#64748b;font-weight:500;}"
        "</style>",
    ]

    x = pad_x
    cy = pad_y + cell_h / 2

    def place_side(mols: list[Chem.Mol], start_x: float) -> float:
        cur_x = start_x
        if not mols:
            parts.append(
                f'<text x="{cur_x + cell_w/2:.1f}" y="{cy + 4:.1f}" text-anchor="middle" '
                'class="rxn-cond" fill="#94a3b8">(no structure)</text>'
            )
            return cur_x + cell_w
        for idx, mol in enumerate(mols):
            if idx > 0:
                parts.append(
                    f'<text x="{cur_x + plus_w/2:.1f}" y="{cy + 6:.1f}" text-anchor="middle" class="rxn-plus">+</text>'
                )
                cur_x += plus_w
            svg = mol_to_acs_svg(mol, width=cell_w, height=cell_h)
            inner, sw, sh = _strip_svg_wrapper(svg)
            sx = cell_w / sw if sw else 1.0
            sy = cell_h / sh if sh else 1.0
            scale = min(sx, sy)
            ox = cur_x + (cell_w - sw * scale) / 2
            oy = pad_y + (cell_h - sh * scale) / 2
            parts.append(f'<g transform="translate({ox:.2f},{oy:.2f}) scale({scale:.4f})">{inner}</g>')
            cur_x += cell_w
        return cur_x

    x = place_side(lhs_mols, x)

    ax1 = x + 18
    ax2 = x + arrow_w - 22
    amid = (ax1 + ax2) / 2
    parts.append(
        f'<line x1="{ax1:.1f}" y1="{cy:.1f}" x2="{ax2:.1f}" y2="{cy:.1f}" stroke="#0f172a" stroke-width="1.8"/>'
        f'<polygon points="{ax2 + 8:.1f},{cy:.1f} {ax2 - 4:.1f},{cy - 5:.1f} {ax2 - 1:.1f},{cy:.1f} {ax2 - 4:.1f},{cy + 5:.1f}" fill="#0f172a"/>'
    )
    if top_text.strip():
        lines = [line.strip() for line in top_text.split("|") if line.strip()]
        for li, line in enumerate(reversed(lines[:3])):
            ly = cy - 12 - li * 15
            parts.append(
                f'<text x="{amid:.1f}" y="{ly:.1f}" text-anchor="middle" class="rxn-cond">{html.escape(line)}</text>'
            )
    if bottom_text.strip():
        lines = [line.strip() for line in bottom_text.split("|") if line.strip()]
        for li, line in enumerate(lines[:3]):
            ly = cy + 20 + li * 15
            parts.append(
                f'<text x="{amid:.1f}" y="{ly:.1f}" text-anchor="middle" class="rxn-cond">{html.escape(line)}</text>'
            )

    place_side(rhs_mols, x + arrow_w)
    parts.append("</svg>")
    return "\n".join(parts)


def _append_mol_as_cdxml_fragment(
    page: ET.Element,
    mol: Chem.Mol,
    center_x: float,
    center_y: float,
    id_counter: list[int],
) -> tuple[float, float]:
    def next_id() -> str:
        val = id_counter[0]
        id_counter[0] += 1
        return str(val)

    mol_2d = _ensure_2d_coords(mol)
    conf = mol_2d.GetConformer()

    bond_lengths = []
    for bond in mol_2d.GetBonds():
        p1 = conf.GetAtomPosition(bond.GetBeginAtomIdx())
        p2 = conf.GetAtomPosition(bond.GetEndAtomIdx())
        dist = math.hypot(p2.x - p1.x, p2.y - p1.y)
        if dist > 1e-3:
            bond_lengths.append(dist)
    avg_len = sorted(bond_lengths)[len(bond_lengths) // 2] if bond_lengths else 1.5
    scale = CDXML_BOND_LEN_PT / avg_len

    xs = [conf.GetAtomPosition(i).x for i in range(mol_2d.GetNumAtoms())]
    ys = [conf.GetAtomPosition(i).y for i in range(mol_2d.GetNumAtoms())]
    mid_x = (min(xs) + max(xs)) / 2 if xs else 0.0
    mid_y = (min(ys) + max(ys)) / 2 if ys else 0.0

    frag = ET.SubElement(page, "fragment", id=next_id())
    atom_ids: dict[int, str] = {}
    placed_xs: list[float] = []

    for atom in mol_2d.GetAtoms():
        idx = atom.GetIdx()
        aid = next_id()
        atom_ids[idx] = aid
        pos = conf.GetAtomPosition(idx)
        cx = center_x + (pos.x - mid_x) * scale
        cy = center_y - (pos.y - mid_y) * scale
        placed_xs.append(cx)
        attrib = {"id": aid, "p": f"{cx:.2f} {cy:.2f}"}
        elem_num = atom.GetAtomicNum()
        if elem_num != 6:
            attrib["Element"] = str(elem_num)
        if atom.GetFormalCharge() != 0:
            attrib["Charge"] = str(atom.GetFormalCharge())
        if atom.GetIsotope() != 0:
            attrib["Isotope"] = str(atom.GetIsotope())
        ET.SubElement(frag, "n", attrib=attrib)

    for bond in mol_2d.GetBonds():
        b_attrib = {
            "id": next_id(),
            "B": atom_ids[bond.GetBeginAtomIdx()],
            "E": atom_ids[bond.GetEndAtomIdx()],
        }
        btype = bond.GetBondType()
        if btype == Chem.BondType.DOUBLE:
            b_attrib["Order"] = "2"
        elif btype == Chem.BondType.TRIPLE:
            b_attrib["Order"] = "3"
        elif btype == Chem.BondType.AROMATIC:
            b_attrib["Order"] = "1.5"
        else:
            b_attrib["Order"] = "1"
        bdir = bond.GetBondDir()
        if bdir == Chem.BondDir.BEGINWEDGE:
            b_attrib["Display"] = "WedgeBegin"
        elif bdir == Chem.BondDir.BEGINDASH:
            b_attrib["Display"] = "WedgedHashBegin"
        ET.SubElement(frag, "b", attrib=b_attrib)

    return (min(placed_xs), max(placed_xs)) if placed_xs else (center_x, center_x)


def export_experiment_cdxml(exp: Experiment) -> str:
    cdxml = ET.Element(
        "CDXML",
        attrib={
            "CreationProgram": "e-openote",
            "BoundingBox": "0 0 700 260",
            "WindowPosition": "0 0",
            "WindowSize": "-2147483648 -2147483648",
            "BondLength": f"{CDXML_BOND_LEN_PT}",
            "HashSpacing": "2.50",
            "MarginWidth": "1.60",
            "LineWidth": "0.60",
            "BoldWidth": "2.00",
        },
    )
    id_counter = [1]
    page = ET.SubElement(cdxml, "page", id=str(id_counter[0]))
    id_counter[0] += 1

    def parse_rows(rows: list, only_reactant: bool = False) -> list[Chem.Mol]:
        out: list[Chem.Mol] = []
        for r in rows:
            if only_reactant and getattr(r, "role", "") not in ("reactant", "reagent"):
                continue
            smi = getattr(r, "smiles", "") or ""
            mb = getattr(r, "molblock", "") or ""
            m = _mol_from_molblock_flexible(mb) if mb.strip() else None
            if m is None and smi.strip():
                m = _mol_from_smiles_flexible(smi.strip())
            if m is not None:
                out.append(m)
        return out

    lhs_mols = parse_rows(exp.reagents, only_reactant=True)
    if not lhs_mols:
        lhs_mols = parse_rows(exp.reagents, only_reactant=False)
    rhs_mols = parse_rows(exp.products, only_reactant=False)

    cy = 130.0
    cur_x = 90.0
    spacing = 105.0

    for idx, mol in enumerate(lhs_mols):
        if idx > 0:
            t_id = str(id_counter[0]); id_counter[0] += 1
            t = ET.SubElement(page, "t", id=t_id, p=f"{cur_x - spacing / 2:.2f} {cy + 4:.2f}", Justification="Center")
            s = ET.SubElement(t, "s", font="3", size="10")
            s.text = "+"
        _, max_x = _append_mol_as_cdxml_fragment(page, mol, cur_x, cy, id_counter)
        cur_x = max(cur_x + spacing, max_x + 70.0)

    arrow_start = max(cur_x, 210.0)
    arrow_end = arrow_start + 120.0
    arrow_id = str(id_counter[0]); id_counter[0] += 1
    ET.SubElement(
        page,
        "graphic",
        id=arrow_id,
        BoundingBox=f"{arrow_start:.2f} {cy:.2f} {arrow_end:.2f} {cy:.2f}",
        GraphicType="Line",
        ArrowType="FullHead",
        HeadSize="1000",
    )

    top_parts = [r.name for r in exp.reagents if r.role in ("catalyst", "ligand", "base", "acid") and r.name]
    cond_top = ", ".join(top_parts[:4])
    cond_bot = " / ".join(filter(None, [
        ", ".join(s.name for s in exp.solvents if s.name),
        exp.temperature,
        exp.duration,
    ]))
    mid_arrow = (arrow_start + arrow_end) / 2
    if cond_top:
        t_id = str(id_counter[0]); id_counter[0] += 1
        t = ET.SubElement(page, "t", id=t_id, p=f"{mid_arrow:.2f} {cy - 12:.2f}", Justification="Center")
        s = ET.SubElement(t, "s", font="3", size="8")
        s.text = cond_top
    if cond_bot:
        t_id = str(id_counter[0]); id_counter[0] += 1
        t = ET.SubElement(page, "t", id=t_id, p=f"{mid_arrow:.2f} {cy + 18:.2f}", Justification="Center")
        s = ET.SubElement(t, "s", font="3", size="8")
        s.text = cond_bot

    cur_x = arrow_end + 85.0
    for idx, mol in enumerate(rhs_mols):
        if idx > 0:
            t_id = str(id_counter[0]); id_counter[0] += 1
            t = ET.SubElement(page, "t", id=t_id, p=f"{cur_x - spacing / 2:.2f} {cy + 4:.2f}", Justification="Center")
            s = ET.SubElement(t, "s", font="3", size="10")
            s.text = "+"
        _, max_x = _append_mol_as_cdxml_fragment(page, mol, cur_x, cy, id_counter)
        cur_x = max(cur_x + spacing, max_x + 70.0)

    xml_body = ET.tostring(cdxml, encoding="unicode")
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE CDXML SYSTEM "http://www.cambridgesoft.com/xml/cdxml.dtd">\n' + xml_body
