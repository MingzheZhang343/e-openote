"""Deterministic stoichiometry, solvent volume, yield, and mass-balance engine."""

from __future__ import annotations

from typing import Optional

from .models import Experiment


def _r(value: Optional[float], digits: int = 4) -> Optional[float]:
    if value is None:
        return None
    return round(float(value), digits)


def _purity_frac(purity_pct: Optional[float]) -> float:
    if purity_pct is None or purity_pct <= 0 or purity_pct > 100:
        return 1.0
    return float(purity_pct) / 100.0


def recalculate_experiment(exp: Experiment) -> Experiment:
    """Recalculate all linked stoichiometry, solvent, yield, and mass-balance fields.

    Returns a new Experiment copy so calculations are deterministic and side-effect free.
    """
    result = exp.model_copy(deep=True)
    warnings: list[str] = []

    # 1. Identify single limiting reagent
    limiting_idx: Optional[int] = None
    if result.reagents:
        for i, row in enumerate(result.reagents):
            if row.is_limiting:
                limiting_idx = i
                break
        if limiting_idx is None:
            limiting_idx = 0
        for i, row in enumerate(result.reagents):
            row.is_limiting = i == limiting_idx

    # 2. Compute limiting reagent mmol & physical quantities
    limiting_mmol: Optional[float] = None
    if limiting_idx is not None:
        lim = result.reagents[limiting_idx]
        p_frac = _purity_frac(lim.purity_pct)
        lim.purity_pct = round(p_frac * 100.0, 2)

        if lim.input_mode == "mass_mg" and lim.mass_mg is not None and lim.mw and lim.mw > 0:
            limiting_mmol = (lim.mass_mg * p_frac) / lim.mw
        elif lim.input_mode == "volume_ml" and lim.volume_ml is not None:
            if lim.molarity_m and lim.molarity_m > 0:
                limiting_mmol = lim.volume_ml * lim.molarity_m
            elif lim.density_g_ml and lim.density_g_ml > 0 and lim.mw and lim.mw > 0:
                limiting_mmol = (lim.volume_ml * lim.density_g_ml * 1000.0 * p_frac) / lim.mw
        elif lim.mmol is not None:
            limiting_mmol = lim.mmol
        elif lim.mass_mg is not None and lim.mw and lim.mw > 0:
            limiting_mmol = (lim.mass_mg * p_frac) / lim.mw
        elif lim.volume_ml is not None:
            if lim.molarity_m and lim.molarity_m > 0:
                limiting_mmol = lim.volume_ml * lim.molarity_m
            elif lim.density_g_ml and lim.density_g_ml > 0 and lim.mw and lim.mw > 0:
                limiting_mmol = (lim.volume_ml * lim.density_g_ml * 1000.0 * p_frac) / lim.mw

        lim.equiv = 1.0
        lim.mmol = _r(limiting_mmol)
        if limiting_mmol is not None:
            if lim.mw and lim.mw > 0:
                lim.mass_mg = _r((limiting_mmol * lim.mw) / p_frac, 4)
            if lim.molarity_m and lim.molarity_m > 0:
                lim.volume_ml = _r(limiting_mmol / lim.molarity_m, 4)
            elif lim.density_g_ml and lim.density_g_ml > 0 and lim.mass_mg is not None:
                lim.volume_ml = _r((lim.mass_mg / 1000.0) / lim.density_g_ml, 4)
        if (lim.mass_mg is not None or lim.mmol is not None) and (not lim.mw or lim.mw <= 0):
            warnings.append(f"Missing MW for limiting reagent '{lim.name or 'Unnamed'}'.")

    result.scale_mmol = _r(limiting_mmol)

    # 3. Compute non-limiting reagents
    for i, row in enumerate(result.reagents):
        if i == limiting_idx:
            continue
        p_frac = _purity_frac(row.purity_pct)
        row.purity_pct = round(p_frac * 100.0, 2)
        mmol: Optional[float] = None

        if row.input_mode == "mass_mg" and row.mass_mg is not None and row.mw and row.mw > 0:
            mmol = (row.mass_mg * p_frac) / row.mw
            if limiting_mmol and limiting_mmol > 0:
                row.equiv = _r(mmol / limiting_mmol, 4)
        elif row.input_mode == "volume_ml" and row.volume_ml is not None:
            if row.molarity_m and row.molarity_m > 0:
                mmol = row.volume_ml * row.molarity_m
            elif row.density_g_ml and row.density_g_ml > 0 and row.mw and row.mw > 0:
                mmol = (row.volume_ml * row.density_g_ml * 1000.0 * p_frac) / row.mw
            if mmol is not None and limiting_mmol and limiting_mmol > 0:
                row.equiv = _r(mmol / limiting_mmol, 4)
        elif row.input_mode == "mmol" and row.mmol is not None:
            mmol = row.mmol
            if limiting_mmol and limiting_mmol > 0:
                row.equiv = _r(mmol / limiting_mmol, 4)
        elif row.equiv is not None and limiting_mmol is not None:
            mmol = limiting_mmol * row.equiv
        elif row.mmol is not None:
            mmol = row.mmol
            if limiting_mmol and limiting_mmol > 0:
                row.equiv = _r(mmol / limiting_mmol, 4)

        row.mmol = _r(mmol, 4)
        if mmol is not None:
            if row.mw and row.mw > 0:
                row.mass_mg = _r((mmol * row.mw) / p_frac, 4)
            if row.molarity_m and row.molarity_m > 0:
                row.volume_ml = _r(mmol / row.molarity_m, 4)
            elif row.density_g_ml and row.density_g_ml > 0 and row.mass_mg is not None:
                row.volume_ml = _r((row.mass_mg / 1000.0) / row.density_g_ml, 4)

        if (row.mass_mg is not None or row.mmol is not None) and (not row.mw or row.mw <= 0):
            warnings.append(f"Missing MW for reagent '{row.name or 'Unnamed'}'.")

    # 4. Solvents
    total_solvent_ml = 0.0
    has_solvent_vol = False
    for s in result.solvents:
        if s.mode == "concentration":
            if s.target_concentration_m and s.target_concentration_m > 0 and limiting_mmol is not None:
                s.volume_ml = _r(limiting_mmol / s.target_concentration_m, 4)
        elif s.mode == "ml_per_mmol":
            if s.ml_per_mmol is not None and s.ml_per_mmol >= 0 and limiting_mmol is not None:
                s.volume_ml = _r(limiting_mmol * s.ml_per_mmol, 4)
        elif s.mode == "fixed_ml":
            if s.volume_ml is not None and s.volume_ml > 0 and limiting_mmol is not None:
                s.target_concentration_m = _r(limiting_mmol / s.volume_ml, 4)
        if s.volume_ml is not None and s.volume_ml > 0:
            total_solvent_ml += s.volume_ml
            has_solvent_vol = True

    result.total_solvent_ml = _r(total_solvent_ml, 4) if has_solvent_vol else None
    if has_solvent_vol and total_solvent_ml > 0 and limiting_mmol is not None and limiting_mmol > 0:
        result.overall_concentration_m = _r(limiting_mmol / total_solvent_ml, 4)
    else:
        result.overall_concentration_m = None

    # 5. Products, yield, and mass balance
    for p in result.products:
        coeff = p.stoich_coeff if p.stoich_coeff and p.stoich_coeff > 0 else 1.0
        p.stoich_coeff = coeff
        theo_mmol: Optional[float] = None
        theo_mass_mg: Optional[float] = None

        if limiting_mmol is not None:
            theo_mmol = limiting_mmol * coeff
            if p.mw and p.mw > 0:
                theo_mass_mg = theo_mmol * p.mw

        p.theoretical_mmol = _r(theo_mmol, 4)
        p.theoretical_mass_mg = _r(theo_mass_mg, 4)

        if p.actual_mass_mg is not None and p.mw and p.mw > 0:
            p.actual_mmol = _r(p.actual_mass_mg / p.mw, 4)
            if theo_mass_mg and theo_mass_mg > 0:
                p.isolated_yield_pct = _r((p.actual_mass_mg / theo_mass_mg) * 100.0, 2)
            else:
                p.isolated_yield_pct = None
        else:
            p.actual_mmol = None
            p.isolated_yield_pct = None

        if p.rsm_pct is not None:
            base_yield = p.nmr_yield_pct if p.nmr_yield_pct is not None else (p.isolated_yield_pct or 0.0)
            p.mass_balance_pct = _r(base_yield + p.rsm_pct, 2)
        else:
            p.mass_balance_pct = None

        if p.isolated_yield_pct is not None and p.isolated_yield_pct > 105.0:
            warnings.append(
                f"Isolated yield for '{p.name or 'Product'}' is {p.isolated_yield_pct:.1f}% (>105%) — check for residual solvent or inorganic salts."
            )
        if p.mass_balance_pct is not None and p.mass_balance_pct < 70.0:
            warnings.append(
                f"Mass balance for '{p.name or 'Product'}' is {p.mass_balance_pct:.1f}% (<70%) — check for side reactions, volatility, or workup loss."
            )

    result.warnings = warnings
    return result
