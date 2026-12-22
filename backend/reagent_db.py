"""Built-in library (~165 entries) + persistent user custom reagent/catalyst store."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _r(
    name: str,
    category: str,
    role: str,
    mw: Optional[float],
    smiles: str = "",
    density: Optional[float] = None,
    molarity: Optional[float] = None,
    purity: float = 100.0,
    cas: str = "",
    aliases: Optional[list[str]] = None,
    formula: str = "",
    bp_c: Optional[float] = None,
) -> dict:
    return {
        "name": name,
        "aliases": aliases or [],
        "category": category,
        "role": role,
        "smiles": smiles,
        "formula": formula,
        "mw": mw,
        "density_g_ml": density,
        "molarity_m": molarity,
        "purity_pct": purity,
        "bp_c": bp_c,
        "cas": cas,
    }


REAGENT_LIBRARY: list[dict] = [
    # ==================== SOLVENTS (31) ====================
    _r("THF", "solvent", "reagent", 72.11, "C1CCOC1", 0.889, cas="109-99-9", aliases=["tetrahydrofuran", "oxolane"], bp_c=66.0),
    _r("2-MeTHF", "solvent", "reagent", 86.13, "CC1CCCO1", 0.854, cas="96-47-9", aliases=["2-methyltetrahydrofuran"], bp_c=80.0),
    _r("DCM", "solvent", "reagent", 84.93, "ClCCl", 1.3266, cas="75-09-2", aliases=["dichloromethane", "ch2cl2", "methylene chloride"], bp_c=40.0),
    _r("DCE", "solvent", "reagent", 98.96, "ClCCCl", 1.253, cas="107-06-2", aliases=["1,2-dichloroethane"], bp_c=83.5),
    _r("CHCl3", "solvent", "reagent", 119.38, "ClC(Cl)Cl", 1.483, cas="67-66-3", aliases=["chloroform"], bp_c=61.2),
    _r("DMF", "solvent", "reagent", 73.09, "CN(C)C=O", 0.944, cas="68-12-2", aliases=["n,n-dimethylformamide", "dimethylformamide"], bp_c=153.0),
    _r("DMAc", "solvent", "reagent", 87.12, "CC(=O)N(C)C", 0.937, cas="127-19-5", aliases=["dma", "n,n-dimethylacetamide"], bp_c=165.0),
    _r("DMSO", "solvent", "reagent", 78.13, "CS(=O)C", 1.100, cas="67-68-5", aliases=["dimethyl sulfoxide"], bp_c=189.0),
    _r("NMP", "solvent", "reagent", 99.13, "CN1CCCC1=O", 1.028, cas="872-50-4", aliases=["n-methyl-2-pyrrolidone"], bp_c=202.0),
    _r("MeCN", "solvent", "reagent", 41.05, "CC#N", 0.786, cas="75-05-8", aliases=["acetonitrile", "ch3cn", "acn"], bp_c=82.0),
    _r("MeOH", "solvent", "reagent", 32.04, "CO", 0.792, cas="67-56-1", aliases=["methanol", "ch3oh"], bp_c=65.0),
    _r("EtOH", "solvent", "reagent", 46.07, "CCO", 0.789, cas="64-17-5", aliases=["ethanol", "c2h5oh"], bp_c=78.0),
    _r("iPrOH", "solvent", "reagent", 60.10, "CC(C)O", 0.786, cas="67-63-0", aliases=["isopropanol", "2-propanol", "ipa"], bp_c=82.5),
    _r("t-BuOH", "solvent", "reagent", 74.12, "CC(C)(C)O", 0.781, cas="75-65-0", aliases=["tert-butanol", "tbuoh"], bp_c=82.4),
    _r("EtOAc", "solvent", "reagent", 88.11, "CCOC(=O)C", 0.902, cas="141-78-6", aliases=["ethyl acetate", "ea"], bp_c=77.0),
    _r("Toluene", "solvent", "reagent", 92.14, "Cc1ccccc1", 0.867, cas="108-88-3", aliases=["phme", "tol"], bp_c=111.0),
    _r("o-Xylene", "solvent", "reagent", 106.17, "Cc1ccccc1C", 0.880, cas="95-47-6", aliases=["xylene"], bp_c=144.0),
    _r("1,4-Dioxane", "solvent", "reagent", 88.11, "C1COCCO1", 1.033, cas="123-91-1", aliases=["dioxane"], bp_c=101.0),
    _r("DME", "solvent", "reagent", 90.12, "COCCOC", 0.868, cas="110-71-4", aliases=["1,2-dimethoxyethane", "monoglyme"], bp_c=85.0),
    _r("Water", "solvent", "reagent", 18.015, "O", 0.998, cas="7732-18-5", aliases=["h2o", "deionized water"], bp_c=100.0),
    _r("Hexane", "solvent", "reagent", 86.18, "CCCCCC", 0.659, cas="110-54-3", aliases=["n-hexane", "hexanes"], bp_c=69.0),
    _r("Pentane", "solvent", "reagent", 72.15, "CCCCC", 0.626, cas="109-66-0", aliases=["n-pentane"], bp_c=36.0),
    _r("Cyclohexane", "solvent", "reagent", 84.16, "C1CCCCC1", 0.779, cas="110-82-7", bp_c=80.7),
    _r("Et2O", "solvent", "reagent", 74.12, "CCOCC", 0.713, cas="60-29-7", aliases=["diethyl ether", "ether"], bp_c=34.6),
    _r("MTBE", "solvent", "reagent", 88.15, "COC(C)(C)C", 0.740, cas="1634-04-4", aliases=["tert-butyl methyl ether"], bp_c=55.2),
    _r("CPME", "solvent", "reagent", 100.16, "COC1CCCC1", 0.860, cas="5614-37-9", aliases=["cyclopentyl methyl ether"], bp_c=106.0),
    _r("Acetone", "solvent", "reagent", 58.08, "CC(=O)C", 0.784, cas="67-64-1", aliases=["propanone"], bp_c=56.0),
    _r("HFIP", "solvent", "reagent", 168.04, "OC(C(F)(F)F)C(F)(F)F", 1.596, cas="920-66-1", aliases=["hexafluoroisopropanol"], bp_c=58.2),
    _r("TFE", "solvent", "reagent", 100.04, "OCC(F)(F)F", 1.373, cas="75-89-8", aliases=["2,2,2-trifluoroethanol"], bp_c=74.0),
    _r("PhCF3", "solvent", "reagent", 146.11, "FC(F)(F)c1ccccc1", 1.188, cas="98-08-8", aliases=["trifluorotoluene", "benzotrifluoride", "btf"], bp_c=102.0),
    _r("PhCl", "solvent", "reagent", 112.56, "Clc1ccccc1", 1.106, cas="108-90-7", aliases=["chlorobenzene"], bp_c=131.0),

    # ==================== BASES (41) ====================
    _r("Et3N", "base", "base", 101.19, "CCN(CC)CC", 0.726, cas="121-44-8", aliases=["triethylamine", "tea"]),
    _r("DIPEA", "base", "base", 129.24, "CCN(C(C)C)C(C)C", 0.742, cas="7087-68-5", aliases=["hunigs base", "n,n-diisopropylethylamine", "ipr2net"]),
    _r("Pyridine", "base", "base", 79.10, "c1ccncc1", 0.982, cas="110-86-1", aliases=["py"]),
    _r("2,6-Lutidine", "base", "base", 107.15, "Cc1cccc(C)n1", 0.925, cas="108-48-5", aliases=["lutidine", "2,6-dimethylpyridine"]),
    _r("DBU", "base", "base", 152.24, "C1CCC2=NCCCN2CC1", 1.018, cas="6674-22-2"),
    _r("DBN", "base", "base", 124.18, "C1CCN2CCCN=C2C1", 1.005, cas="3001-72-7"),
    _r("DABCO", "base", "base", 112.17, "C1CN2CCN1CC2", cas="280-57-9"),
    _r("DMAP", "base", "catalyst", 122.17, "CN(C)c1ccncc1", cas="1122-58-3", aliases=["4-dimethylaminopyridine"]),
    _r("Imidazole", "base", "base", 68.08, "c1c[nH]cn1", cas="288-32-4"),
    _r("NMM", "base", "base", 101.15, "CN1CCOCC1", 0.920, cas="109-02-4", aliases=["n-methylmorpholine"]),
    _r("TMEDA", "base", "ligand", 116.20, "CN(C)CCN(C)C", 0.775, cas="110-18-9"),
    _r("K2CO3", "base", "base", 138.21, "[K+].[K+].[O-]C([O-])=O", cas="584-08-7", aliases=["potassium carbonate"], formula="CK2O3"),
    _r("Cs2CO3", "base", "base", 325.82, "[Cs+].[Cs+].[O-]C([O-])=O", cas="534-17-8", aliases=["cesium carbonate", "caesium carbonate"], formula="CCs2O3"),
    _r("Na2CO3", "base", "base", 105.99, "[Na+].[Na+].[O-]C([O-])=O", cas="497-19-8", aliases=["sodium carbonate"], formula="CNa2O3"),
    _r("NaHCO3", "base", "base", 84.01, "[Na+].[O-]C(=O)O", cas="144-55-8", aliases=["sodium bicarbonate"], formula="CHNaO3"),
    _r("KHCO3", "base", "base", 100.12, "[K+].[O-]C(=O)O", cas="298-14-6", aliases=["potassium bicarbonate"], formula="CHKO3"),
    _r("K3PO4", "base", "base", 212.27, "[K+].[K+].[K+].[O-]P([O-])([O-])=O", cas="7778-53-2", aliases=["potassium phosphate"], formula="K3O4P"),
    _r("K2HPO4", "base", "base", 174.18, "[K+].[K+].[O-]P([O-])(=O)O", cas="7758-11-4", formula="HK2O4P"),
    _r("NaOH", "base", "base", 40.00, "[Na+].[OH-]", cas="1310-73-2", aliases=["sodium hydroxide"], formula="HNaO"),
    _r("KOH", "base", "base", 56.11, "[K+].[OH-]", cas="1310-58-3", aliases=["potassium hydroxide"], formula="HKO"),
    _r("LiOH·H2O", "base", "base", 41.96, "[Li+].[OH-].O", cas="1310-66-3", aliases=["lioh", "lithium hydroxide monohydrate"], formula="H3LiO2"),
    _r("KOtBu", "base", "base", 112.21, "[K+].CC(C)(C)[O-]", cas="865-47-4", aliases=["potassium tert-butoxide", "tbuok", "t-buok"], formula="C4H9KO"),
    _r("NaOtBu", "base", "base", 96.10, "[Na+].CC(C)(C)[O-]", cas="865-48-5", aliases=["sodium tert-butoxide", "tbuona", "t-buona"], formula="C4H9NaO"),
    _r("LiOtBu", "base", "base", 80.06, "[Li+].CC(C)(C)[O-]", cas="1907-33-1", aliases=["lithium tert-butoxide", "tbuoli"], formula="C4H9LiO"),
    _r("NaOMe", "base", "base", 54.02, "[Na+].C[O-]", cas="124-41-4", aliases=["sodium methoxide"], formula="CH3NaO"),
    _r("NaOEt", "base", "base", 68.05, "[Na+].CC[O-]", cas="141-52-6", aliases=["sodium ethoxide"], formula="C2H5NaO"),
    _r("NaH (60% in oil)", "base", "base", 24.00, "[Na+].[H-]", purity=60.0, cas="7646-69-7", aliases=["sodium hydride", "nah"], formula="HNa"),
    _r("KH (30% in oil)", "base", "base", 40.11, "[K+].[H-]", purity=30.0, cas="7693-26-7", aliases=["potassium hydride", "kh"], formula="HK"),
    _r("n-BuLi (2.5 M in hexanes)", "base", "base", 64.06, "[Li]CCCC", molarity=2.5, cas="109-72-8", aliases=["buli", "n-butyllithium", "nbuli"]),
    _r("s-BuLi (1.4 M in cyclohexane)", "base", "base", 64.06, "[Li]C(C)CC", molarity=1.4, cas="598-30-1", aliases=["sbuli", "sec-butyllithium"]),
    _r("t-BuLi (1.7 M in pentane)", "base", "base", 64.06, "[Li]C(C)(C)C", molarity=1.7, cas="594-19-4", aliases=["tbuli", "tert-butyllithium"]),
    _r("MeLi (1.6 M in Et2O)", "base", "base", 21.98, "[Li]C", molarity=1.6, cas="917-54-4", aliases=["methyllithium"]),
    _r("LDA (2.0 M in THF)", "base", "base", 107.12, "[Li+].CC(C)[N-]C(C)C", molarity=2.0, cas="4111-54-0", aliases=["lithium diisopropylamide"]),
    _r("LiHMDS (1.0 M in THF)", "base", "base", 167.33, "[Li+].C[Si](C)(C)[N-][Si](C)(C)C", molarity=1.0, cas="4039-32-1", aliases=["lhmds"]),
    _r("NaHMDS (1.0 M in THF)", "base", "base", 183.38, "[Na+].C[Si](C)(C)[N-][Si](C)(C)C", molarity=1.0, cas="1070-89-9", aliases=["nhmds"]),
    _r("KHMDS (1.0 M in THF)", "base", "base", 199.48, "[K+].C[Si](C)(C)[N-][Si](C)(C)C", molarity=1.0, cas="40949-94-8", aliases=["khmds"]),
    _r("NaOAc", "base", "base", 82.03, "[Na+].CC([O-])=O", cas="127-09-3", aliases=["sodium acetate"], formula="C2H3NaO2"),
    _r("KOAc", "base", "base", 98.14, "[K+].CC([O-])=O", cas="127-08-2", aliases=["potassium acetate"], formula="C2H3KO2"),
    _r("CsOAc", "base", "base", 191.95, "[Cs+].CC([O-])=O", cas="3396-11-0", aliases=["cesium acetate"], formula="C2H3CsO2"),
    _r("Ag2CO3", "base", "base", 275.75, "", cas="534-16-7", aliases=["silver carbonate"], formula="CAg2O3"),
    _r("Ag2O", "base", "base", 231.74, "", cas="20667-12-3", aliases=["silver(i) oxide"], formula="Ag2O"),

    # ==================== TRANSITION-METAL CATALYSTS & SALTS (44) ====================
    _r("Pd(PPh3)4", "catalyst", "catalyst", 1155.56, "[Pd](P(c1ccccc1)(c1ccccc1)c1ccccc1)(P(c1ccccc1)(c1ccccc1)c1ccccc1)(P(c1ccccc1)(c1ccccc1)c1ccccc1)P(c1ccccc1)(c1ccccc1)c1ccccc1", cas="14221-01-3", aliases=["tetrakis", "tetrakis(triphenylphosphine)palladium"], formula="C72H60P4Pd"),
    _r("Pd(OAc)2", "catalyst", "catalyst", 224.51, "CC(=O)O[Pd]OC(C)=O", cas="3375-31-3", aliases=["palladium acetate", "pd(oac)2"], formula="C4H6O4Pd"),
    _r("Pd2(dba)3", "catalyst", "catalyst", 915.72, "", cas="51364-51-3", aliases=["tris(dibenzylideneacetone)dipalladium", "pd2dba3"], formula="C51H42O3Pd2"),
    _r("Pd(dba)2", "catalyst", "catalyst", 575.00, "", cas="32005-36-0", aliases=["bis(dibenzylideneacetone)palladium"], formula="C34H28O2Pd"),
    _r("PdCl2", "catalyst", "catalyst", 177.33, "Cl[Pd]Cl", cas="7647-10-1", aliases=["palladium chloride"], formula="Cl2Pd"),
    _r("PdCl2(PPh3)2", "catalyst", "catalyst", 701.90, "Cl[Pd](Cl)(P(c1ccccc1)(c1ccccc1)c1ccccc1)P(c1ccccc1)(c1ccccc1)c1ccccc1", cas="13965-03-2", aliases=["pd(pph3)2cl2"], formula="C36H30Cl2P2Pd"),
    _r("Pd(dppf)Cl2", "catalyst", "catalyst", 731.70, "", cas="72287-26-4", aliases=["dppf palladium", "pdcl2(dppf)"], formula="C34H28Cl2FeP2Pd"),
    _r("Pd(dppf)Cl2·DCM", "catalyst", "catalyst", 816.63, "", cas="95464-05-4", aliases=["pd(dppf)cl2.ch2cl2"], formula="C35H30Cl4FeP2Pd"),
    _r("Pd(dtbpf)Cl2", "catalyst", "catalyst", 651.75, "", cas="95408-45-0", aliases=["pdcl2(dtbpf)"], formula="C26H44Cl2FeP2Pd"),
    _r("Pd(TFA)2", "catalyst", "catalyst", 332.45, "O=C(O[Pd]OC(=O)C(F)(F)F)C(F)(F)F", cas="42196-31-6", aliases=["palladium trifluoroacetate"], formula="C4F6O4Pd"),
    _r("[Pd(allyl)Cl]2", "catalyst", "catalyst", 365.89, "", cas="12012-95-2", aliases=["allylpalladium chloride dimer"], formula="C6H10Cl2Pd2"),
    _r("Pd/C (10 wt%)", "catalyst", "catalyst", 106.42, "", purity=10.0, cas="7440-05-3", aliases=["palladium on carbon", "pd/c"], formula="Pd"),
    _r("Pd(OH)2/C", "catalyst", "catalyst", 140.43, "", purity=20.0, cas="12135-22-7", aliases=["pearlmans catalyst"], formula="H2O2Pd"),
    _r("NiCl2", "catalyst", "catalyst", 129.60, "Cl[Ni]Cl", cas="7718-54-9", aliases=["nickel chloride"], formula="Cl2Ni"),
    _r("NiCl2·6H2O", "catalyst", "catalyst", 237.69, "", cas="7791-20-0", aliases=["nickel chloride hexahydrate"], formula="Cl2H12NiO6"),
    _r("NiCl2(dme)", "catalyst", "catalyst", 219.72, "", cas="29046-78-4", aliases=["nicl2·glyme", "nicl2(glyme)"], formula="C4H10Cl2NiO2"),
    _r("NiBr2(dme)", "catalyst", "catalyst", 308.62, "", cas="28923-39-9", aliases=["nibr2·glyme"], formula="C4H10Br2NiO2"),
    _r("Ni(cod)2", "catalyst", "catalyst", 275.06, "", cas="1295-35-8", aliases=["bis(1,5-cyclooctadiene)nickel"], formula="C16H24Ni"),
    _r("Ni(acac)2", "catalyst", "catalyst", 256.91, "", cas="3264-82-2", formula="C10H14NiO4"),
    _r("CuI", "catalyst", "catalyst", 190.45, "[Cu]I", cas="7681-65-4", aliases=["copper(i) iodide", "cuprous iodide"], formula="CuI"),
    _r("CuBr", "catalyst", "catalyst", 143.45, "[Cu]Br", cas="7787-70-4", aliases=["copper(i) bromide"], formula="BrCu"),
    _r("CuCl", "catalyst", "catalyst", 99.00, "[Cu]Cl", cas="7758-89-6", aliases=["copper(i) chloride"], formula="ClCu"),
    _r("Cu(OAc)2", "catalyst", "catalyst", 181.63, "CC(=O)O[Cu]OC(C)=O", cas="142-71-2", aliases=["copper(ii) acetate"], formula="C4H6CuO4"),
    _r("Cu(OTf)2", "catalyst", "catalyst", 361.68, "", cas="34946-82-2", aliases=["copper(ii) triflate"], formula="C2CuF6O6S2"),
    _r("Cu2O", "catalyst", "catalyst", 143.09, "", cas="1317-39-1", aliases=["copper(i) oxide"], formula="Cu2O"),
    _r("Cu(MeCN)4PF6", "catalyst", "catalyst", 372.72, "", cas="64443-05-6", formula="C8H12CuF6N4P"),
    _r("FeCl3", "catalyst", "catalyst", 162.20, "Cl[Fe](Cl)Cl", cas="7705-08-0", aliases=["iron(iii) chloride", "ferric chloride"], formula="Cl3Fe"),
    _r("FeCl2", "catalyst", "catalyst", 126.75, "Cl[Fe]Cl", cas="7758-94-3", aliases=["iron(ii) chloride"], formula="Cl2Fe"),
    _r("Fe(acac)3", "catalyst", "catalyst", 353.17, "", cas="14024-18-1", formula="C15H21FeO6"),
    _r("RuCl3·xH2O", "catalyst", "catalyst", 207.43, "", cas="14898-67-0", aliases=["rucl3"], formula="Cl3Ru"),
    _r("Grubbs II", "catalyst", "catalyst", 848.97, "", cas="246047-72-3", aliases=["grubbs 2nd", "grubbs ii"], formula="C46H65Cl2N2PRu"),
    _r("Hoveyda-Grubbs II", "catalyst", "catalyst", 626.62, "", cas="301224-40-8", aliases=["hg-ii"], formula="C31H38Cl2N2ORu"),
    _r("Rh2(OAc)4", "catalyst", "catalyst", 441.99, "", cas="15956-28-2", aliases=["rhodium acetate dimer"], formula="C8H12O8Rh2"),
    _r("[Rh(cod)Cl]2", "catalyst", "catalyst", 493.08, "", cas="12092-47-6", formula="C16H24Cl2Rh2"),
    _r("[Ir(cod)Cl]2", "catalyst", "catalyst", 671.70, "", cas="12112-67-3", formula="C16H24Cl2Ir2"),
    _r("AgOTf", "catalyst", "catalyst", 256.94, "", cas="2923-28-6", aliases=["silver triflate"], formula="CAgF3O3S"),
    _r("AgBF4", "catalyst", "catalyst", 194.67, "", cas="14104-20-2", aliases=["silver tetrafluoroborate"], formula="AgBF4"),
    _r("AgSbF6", "catalyst", "catalyst", 343.62, "", cas="26042-64-8", formula="AgF6Sb"),
    _r("Zn", "catalyst", "reagent", 65.38, "[Zn]", cas="7440-66-6", aliases=["zinc dust", "zinc powder"], formula="Zn"),
    _r("ZnCl2", "catalyst", "catalyst", 136.29, "Cl[Zn]Cl", cas="7646-85-7", aliases=["zinc chloride"], formula="Cl2Zn"),
    _r("Mg", "catalyst", "reagent", 24.305, "[Mg]", cas="7439-95-4", aliases=["magnesium turnings"], formula="Mg"),
    _r("AlCl3", "catalyst", "acid", 133.34, "Cl[Al](Cl)Cl", cas="7446-70-0", aliases=["aluminum chloride"], formula="AlCl3"),
    _r("TiCl4", "catalyst", "acid", 189.68, "Cl[Ti](Cl)(Cl)Cl", 1.726, cas="7550-45-0", aliases=["titanium tetrachloride"], formula="Cl4Ti"),
    _r("Sc(OTf)3", "catalyst", "catalyst", 492.16, "", cas="144026-79-9", aliases=["scandium triflate"], formula="C3F9O9S3Sc"),
    _r("BF3·OEt2", "catalyst", "acid", 141.93, "CCOCC.FB(F)F", 1.150, cas="109-63-7", aliases=["bf3.et2o", "boron trifluoride etherate"], formula="C4H10BF3O"),

    # ==================== PHOSPHINE & N-LIGANDS (20) ====================
    _r("PPh3", "ligand", "ligand", 262.29, "c1ccc(P(c2ccccc2)c2ccccc2)cc1", cas="603-35-0", aliases=["triphenylphosphine"]),
    _r("PCy3", "ligand", "ligand", 280.43, "C1CCC(P(C2CCCCC2)C2CCCCC2)CC1", cas="2622-14-2", aliases=["tricyclohexylphosphine"]),
    _r("P(t-Bu)3", "ligand", "ligand", 202.32, "CC(C)(C)P(C(C)(C)C)C(C)(C)C", cas="13716-12-6", aliases=["ptbu3"]),
    _r("P(o-tol)3", "ligand", "ligand", 304.37, "Cc1ccccc1P(c1ccccc1C)c1ccccc1C", cas="6163-58-2"),
    _r("XPhos", "ligand", "ligand", 476.72, "CC(C)c1cc(C(C)C)c(-c2ccccc2P(C2CCCCC2)C2CCCCC2)c(C(C)C)c1", cas="564483-18-7"),
    _r("SPhos", "ligand", "ligand", 410.53, "COc1cccc(OC)c1-c1ccccc1P(C1CCCCC1)C1CCCCC1", cas="657408-07-6"),
    _r("RuPhos", "ligand", "ligand", 466.63, "CC(C)Oc1cccc(OC(C)C)c1-c1ccccc1P(C1CCCCC1)C1CCCCC1", cas="787618-22-8"),
    _r("BrettPhos", "ligand", "ligand", 536.77, "COc1cc(OC)c(P(C2CCCCC2)C2CCCCC2)c(-c2c(C(C)C)cc(C(C)C)cc2C(C)C)c1", cas="1070663-78-3"),
    _r("DavePhos", "ligand", "ligand", 393.55, "CN(C)c1ccccc1-c1ccccc1P(C1CCCCC1)C1CCCCC1", cas="213697-53-1"),
    _r("JohnPhos", "ligand", "ligand", 298.40, "CC(C)(C)P(c1ccccc1-c1ccccc1)C(C)(C)C", cas="224311-51-7"),
    _r("dppf", "ligand", "ligand", 554.38, "", cas="12150-46-8", formula="C34H28FeP2"),
    _r("dppp", "ligand", "ligand", 412.44, "c1ccc(P(CCCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", cas="6737-42-4"),
    _r("dppe", "ligand", "ligand", 398.42, "c1ccc(P(CCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", cas="1663-45-2"),
    _r("dppb", "ligand", "ligand", 426.47, "c1ccc(P(CCCCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", cas="7688-25-7"),
    _r("BINAP", "ligand", "ligand", 622.67, "c1ccc(P(c2ccccc2)c2ccc3ccccc3c2-c2c(P(c3ccccc3)c3ccccc3)ccc3ccccc23)cc1", cas="98327-87-8", aliases=["rac-binap"]),
    _r("Xantphos", "ligand", "ligand", 578.62, "CC1(C)c2cccc(P(c3ccccc3)c3ccccc3)c2Oc2c(P(c3ccccc3)c3ccccc3)cccc21", cas="161265-03-8"),
    _r("dtbbpy", "ligand", "ligand", 268.40, "CC(C)(C)c1ccnc(-c2cc(C(C)(C)C)ccn2)c1", cas="72914-19-3", aliases=["4,4'-di-tert-butyl-2,2'-bipyridine"]),
    _r("bpy", "ligand", "ligand", 156.18, "c1ccnc(-c2ccccn2)c1", cas="366-18-7", aliases=["2,2'-bipyridine"]),
    _r("1,10-Phenanthroline", "ligand", "ligand", 180.21, "c1cnc2c(c1)ccc1cccnc12", cas="66-71-7", aliases=["phen"]),
    _r("L-Proline", "ligand", "ligand", 115.13, "O=C(O)[C@@H]1CCCN1", cas="147-85-3", aliases=["proline"]),

    # ==================== ACIDS, COUPLING, REDUCTANTS, OXIDANTS, PROTECTING (55) ====================
    _r("TFA", "acid", "acid", 114.02, "O=C(O)C(F)(F)F", 1.489, cas="76-05-1", aliases=["trifluoroacetic acid"]),
    _r("AcOH", "acid", "acid", 60.05, "CC(=O)O", 1.049, cas="64-19-7", aliases=["acetic acid", "hoac"]),
    _r("HCl (4 M in dioxane)", "acid", "acid", 36.46, "Cl", molarity=4.0, cas="7647-01-0", aliases=["hcl dioxane"]),
    _r("H2SO4", "acid", "acid", 98.08, "OS(=O)(=O)O", 1.840, cas="7664-93-9", aliases=["sulfuric acid"]),
    _r("HCOOH", "acid", "acid", 46.03, "O=CO", 1.220, cas="64-18-6", aliases=["formic acid"]),
    _r("TsOH·H2O", "acid", "catalyst", 190.22, "Cc1ccc(S(=O)(=O)O)cc1.O", cas="6192-52-5", aliases=["p-toluenesulfonic acid", "ptsa"]),
    _r("MsOH", "acid", "acid", 96.11, "CS(=O)(=O)O", 1.481, cas="75-75-2", aliases=["methanesulfonic acid"]),
    _r("TfOH", "acid", "acid", 150.08, "O=S(=O)(O)C(F)(F)F", 1.696, cas="1493-13-6", aliases=["triflic acid"]),
    _r("HATU", "reagent", "reagent", 380.23, "CN(C)C(On1nnc2cccnc21)=[N+](C)C.F[P-](F)(F)(F)(F)F", cas="148893-10-1"),
    _r("HBTU", "reagent", "reagent", 379.24, "CN(C)C(On1nnc2ccccc21)=[N+](C)C.F[P-](F)(F)(F)(F)F", cas="94790-37-1"),
    _r("EDCI", "reagent", "reagent", 191.70, "CCN=C=NCCCN(C)C.Cl", cas="25952-53-8", aliases=["edc", "edc.hcl", "edci.hcl"]),
    _r("DCC", "reagent", "reagent", 206.33, "C1CCC(N=C=NC2CCCCC2)CC1", cas="538-75-0"),
    _r("HOBt", "reagent", "additive", 135.12, "On1nnc2ccccc21", cas="2592-95-2"),
    _r("PyBOP", "reagent", "reagent", 520.39, "", cas="128625-52-5", formula="C18H28F6N6OP2"),
    _r("CDI", "reagent", "reagent", 162.15, "O=c1n(cn)c1", cas="530-62-1", aliases=["1,1'-carbonyldiimidazole"]),
    _r("SOCl2", "reagent", "reagent", 118.97, "O=S(Cl)Cl", 1.638, cas="7719-09-7", aliases=["thionyl chloride"]),
    _r("(COCl)2", "reagent", "reagent", 126.93, "O=C(Cl)C(=O)Cl", 1.455, cas="79-37-8", aliases=["oxalyl chloride"]),
    _r("POCl3", "reagent", "reagent", 153.33, "O=P(Cl)(Cl)Cl", 1.645, cas="10025-87-3", aliases=["phosphoryl chloride"]),
    _r("NaBH4", "reagent", "reagent", 37.83, "[Na+].[BH4-]", cas="16940-66-2", aliases=["sodium borohydride"]),
    _r("LiAlH4", "reagent", "reagent", 37.95, "[Li+].[AlH4-]", cas="16853-85-3", aliases=["lah", "lithium aluminium hydride"]),
    _r("DIBAL-H (1.0 M in THF)", "reagent", "reagent", 142.22, "CC(C)C[AlH]CC(C)C", molarity=1.0, cas="1191-15-7", aliases=["dibal", "dibal-h"]),
    _r("NaBH3CN", "reagent", "reagent", 62.84, "[Na+].[BH3-]C#N", cas="25895-60-7"),
    _r("NaBH(OAc)3", "reagent", "reagent", 211.94, "", cas="56553-60-7", aliases=["stab"], formula="C6H10BNaO6"),
    _r("BH3·THF (1.0 M)", "reagent", "reagent", 85.94, "", molarity=1.0, cas="14044-65-6", aliases=["borane-thf"], formula="C4H11BO"),
    _r("mCPBA (77%)", "reagent", "reagent", 172.57, "O=C(OO)c1cccc(Cl)c1", purity=77.0, cas="937-14-4", aliases=["meta-chloroperoxybenzoic acid"]),
    _r("DMP", "reagent", "reagent", 424.14, "", cas="87413-09-0", aliases=["dess-martin periodinane"], formula="C13H13IO8"),
    _r("IBX", "reagent", "reagent", 280.02, "", cas="61717-82-6", formula="C7H5IO4"),
    _r("TEMPO", "reagent", "catalyst", 156.25, "CC1(C)CCCC(C)(C)N1[O]", cas="2564-83-2"),
    _r("NaIO4", "reagent", "reagent", 213.89, "[Na+].[O-][I](=O)(=O)=O", cas="7790-28-5", formula="INaO4"),
    _r("DDQ", "reagent", "reagent", 227.00, "N#CC1=C(C#N)C(=O)C(Cl)=C(Cl)C1=O", cas="84-58-2"),
    _r("Selectfluor", "reagent", "reagent", 354.26, "", cas="140681-55-6", formula="C7H14B2ClF9N2"),
    _r("NBS", "reagent", "reagent", 177.98, "O=C1CCC(=O)N1Br", cas="128-08-5", aliases=["n-bromosuccinimide"]),
    _r("NCS", "reagent", "reagent", 133.53, "O=C1CCC(=O)N1Cl", cas="128-09-6", aliases=["n-chlorosuccinimide"]),
    _r("NIS", "reagent", "reagent", 224.98, "O=C1CCC(=O)N1I", cas="516-12-1", aliases=["n-iodosuccinimide"]),
    _r("I2", "reagent", "reagent", 253.81, "II", cas="7553-56-2", aliases=["iodine"]),
    _r("Boc2O", "reagent", "reagent", 218.25, "CC(C)(C)OC(=O)OC(=O)OC(C)(C)C", 0.950, cas="24424-99-5", aliases=["di-tert-butyl dicarbonate"]),
    _r("CbzCl", "reagent", "reagent", 170.59, "O=C(Cl)OCc1ccccc1", 1.195, cas="501-53-1"),
    _r("FmocCl", "reagent", "reagent", 258.70, "O=C(Cl)OCC1c2ccccc2-c2ccccc21", cas="28920-43-6"),
    _r("TBSCl", "reagent", "reagent", 150.72, "CC(C)(C)[Si](C)(C)Cl", cas="18162-48-6", aliases=["tbdmscl"]),
    _r("TMSCl", "reagent", "reagent", 108.64, "C[Si](C)(C)Cl", 0.856, cas="75-77-4"),
    _r("TIPSCl", "reagent", "reagent", 192.80, "CC(C)[Si](Cl)(C(C)C)C(C)C", 0.901, cas="13154-24-0"),
    _r("MsCl", "reagent", "reagent", 114.55, "CS(=O)(=O)Cl", 1.480, cas="124-63-0", aliases=["mesyl chloride"]),
    _r("TsCl", "reagent", "reagent", 190.65, "Cc1ccc(S(=O)(=O)Cl)cc1", cas="98-59-9", aliases=["tosyl chloride"]),
    _r("Tf2O", "reagent", "reagent", 282.13, "O=S(=O)(OS(=O)(=O)C(F)(F)F)C(F)(F)F", 1.677, cas="358-23-6", aliases=["triflic anhydride"]),
    _r("Ac2O", "reagent", "reagent", 102.09, "CC(=O)OC(C)=O", 1.082, cas="108-24-7", aliases=["acetic anhydride"]),
    _r("B2pin2", "reagent", "reagent", 253.94, "CC1(C)OB(B2OC(C)(C)C(C)(C)O2)OC1(C)C", cas="73183-34-3", aliases=["bis(pinacolato)diboron"]),
    _r("CsF", "reagent", "additive", 151.90, "[Cs+].[F-]", cas="13400-13-0", aliases=["cesium fluoride"], formula="CsF"),
    _r("KF", "reagent", "additive", 58.10, "[K+].[F-]", cas="7789-23-3", aliases=["potassium fluoride"], formula="FK"),
    _r("TBAF (1.0 M in THF)", "reagent", "reagent", 261.46, "CCCC[N+](CCCC)(CCCC)CCCC.[F-]", molarity=1.0, cas="429-41-4"),
    _r("LiCl", "reagent", "additive", 42.39, "[Li+].[Cl-]", cas="7447-41-8", formula="ClLi"),
    _r("NaI", "reagent", "additive", 149.89, "[Na+].[I-]", cas="7681-82-5", formula="INa"),
    _r("KI", "reagent", "additive", 166.00, "[K+].[I-]", cas="7681-11-0", formula="IK"),
    # Demo building blocks
    _r("4-Bromoanisole", "reagent", "reactant", 187.03, "COc1ccc(Br)cc1", 1.494, cas="104-92-7", aliases=["p-bromoanisole", "4-methoxybromobenzene"]),
    _r("Phenylboronic acid", "reagent", "reactant", 121.93, "OB(O)c1ccccc1", cas="98-80-6", aliases=["phb(oh)2", "benzeneboronic acid"]),
    _r("Benzoic acid", "reagent", "reactant", 122.12, "O=C(O)c1ccccc1", cas="65-85-0", aliases=["phcooh"]),
    _r("Benzylamine", "reagent", "reactant", 107.15, "NCc1ccccc1", 0.981, cas="100-46-9", aliases=["bnh2"]),

    # ==================== EXTRA CATALYSIS: Co / Mn / Cr / Mo / W / V (19) ====================
    _r("Co(OAc)2", "catalyst", "catalyst", 177.02, "", cas="71-48-7", aliases=["cobalt acetate"], formula="C4H6CoO4"),
    _r("Co(OAc)2·4H2O", "catalyst", "catalyst", 249.08, "", cas="6147-53-1", aliases=["co(oac)2.4h2o"], formula="C4H14CoO8"),
    _r("CoCl2", "catalyst", "catalyst", 129.84, "Cl[Co]Cl", cas="7646-79-9", formula="Cl2Co"),
    _r("CoBr2", "catalyst", "catalyst", 218.74, "Br[Co]Br", cas="7789-43-7", formula="Br2Co"),
    _r("Co(acac)2", "catalyst", "catalyst", 257.15, "", cas="14024-48-7", formula="C10H14CoO4"),
    _r("Co(acac)3", "catalyst", "catalyst", 356.26, "", cas="21679-46-9", formula="C15H21CoO6"),
    _r("Co2(CO)8", "catalyst", "catalyst", 341.95, "", cas="10210-68-1", formula="C8Co2O8"),
    _r("Cp*Co(CO)I2", "catalyst", "catalyst", 475.96, "", cas="12194-90-0", formula="C11H15CoI2O"),
    _r("Mn(OAc)3·2H2O", "catalyst", "reagent", 268.10, "", cas="19513-05-4", formula="C6H13MnO8"),
    _r("Mn(OAc)2", "catalyst", "catalyst", 173.03, "", cas="638-38-0", formula="C4H6MnO4"),
    _r("MnCl2", "catalyst", "catalyst", 125.84, "Cl[Mn]Cl", cas="7773-01-5", formula="Cl2Mn"),
    _r("MnBr(CO)5", "catalyst", "catalyst", 274.89, "", cas="14516-54-2", formula="C5BrMnO5"),
    _r("MnO2", "catalyst", "reagent", 86.94, "O=[Mn]=O", cas="1313-13-9", aliases=["manganese dioxide"], formula="MnO2"),
    _r("Mn (powder)", "catalyst", "reagent", 54.94, "[Mn]", cas="7439-96-5", aliases=["manganese"], formula="Mn"),
    _r("CrCl2", "catalyst", "catalyst", 122.90, "Cl[Cr]Cl", cas="10049-05-5", formula="Cl2Cr"),
    _r("CrCl3", "catalyst", "catalyst", 158.36, "Cl[Cr](Cl)Cl", cas="10025-73-7", formula="Cl3Cr"),
    _r("Mo(CO)6", "catalyst", "catalyst", 264.00, "", cas="13939-06-5", formula="C6MoO6"),
    _r("W(CO)6", "catalyst", "catalyst", 351.90, "", cas="14040-11-0", formula="C6O6W"),
    _r("VO(acac)2", "catalyst", "catalyst", 265.16, "", cas="3153-26-2", formula="C10H14O5V"),

    # ==================== EXTRA Pd / Ni / Cu PRECATALYSTS & SALTS (21) ====================
    _r("Pd(MeCN)2Cl2", "catalyst", "catalyst", 259.43, "", cas="14592-56-4", aliases=["pdcl2(mecn)2", "pdcl2(ch3cn)2"], formula="C4H6Cl2N2Pd"),
    _r("Pd(PhCN)2Cl2", "catalyst", "catalyst", 383.57, "", cas="14220-64-5", aliases=["pdcl2(phcn)2"], formula="C14H10Cl2N2Pd"),
    _r("Pd(cod)Cl2", "catalyst", "catalyst", 285.51, "", cas="12107-56-1", formula="C8H12Cl2Pd"),
    _r("Pd(P(t-Bu)3)2", "catalyst", "catalyst", 511.05, "", cas="53199-31-8", aliases=["pd(ptbu3)2"], formula="C24H54P2Pd"),
    _r("XPhos Pd G2", "catalyst", "catalyst", 786.76, "", cas="1310584-14-5", formula="C45H58ClNO2PPd"),
    _r("XPhos Pd G3", "catalyst", "catalyst", 846.39, "", cas="1445085-55-1", formula="C46H62NO3PPdS"),
    _r("SPhos Pd G3", "catalyst", "catalyst", 780.24, "", cas="1445085-82-4", formula="C39H46NO5PPdS"),
    _r("RuPhos Pd G3", "catalyst", "catalyst", 836.34, "", cas="1445085-77-7", formula="C43H54NO5PPdS"),
    _r("BrettPhos Pd G3", "catalyst", "catalyst", 906.48, "", cas="1470372-59-8", formula="C48H64NO5PPdS"),
    _r("PEPPSI-IPr", "catalyst", "catalyst", 681.07, "", cas="905459-27-0", formula="C32H40Cl3N3Pd"),
    _r("NiI2", "catalyst", "catalyst", 312.50, "I[Ni]I", cas="13462-90-3", formula="I2Ni"),
    _r("Ni(OTf)2", "catalyst", "catalyst", 356.83, "", cas="60871-84-3", formula="C2F6NiO6S2"),
    _r("Ni(PPh3)2Cl2", "catalyst", "catalyst", 654.17, "", cas="14264-16-5", formula="C36H30Cl2NiP2"),
    _r("Ni(dppp)Cl2", "catalyst", "catalyst", 542.04, "", cas="15629-92-2", formula="C27H26Cl2NiP2"),
    _r("Ni(OAc)2·4H2O", "catalyst", "catalyst", 248.84, "", cas="6018-89-9", formula="C4H14NiO8"),
    _r("CuCl2", "catalyst", "catalyst", 134.45, "Cl[Cu]Cl", cas="7447-39-4", formula="Cl2Cu"),
    _r("CuBr2", "catalyst", "catalyst", 223.35, "Br[Cu]Br", cas="7789-45-9", formula="Br2Cu"),
    _r("Cu(acac)2", "catalyst", "catalyst", 261.76, "", cas="13395-16-9", formula="C10H14CuO4"),
    _r("Cu(MeCN)4BF4", "catalyst", "catalyst", 314.56, "", cas="15418-29-8", formula="C8H12BCuF4N4"),
    _r("CuTc", "catalyst", "catalyst", 190.71, "", cas="68986-76-5", aliases=["copper(i) thiophene-2-carboxylate"], formula="C5H3CuO2S"),
    _r("CuCN", "catalyst", "reagent", 89.56, "N#C[Cu]", cas="544-92-3", formula="CCuN"),

    # ==================== Ru / Rh / Ir / Pt / Au / PHOTOCATALYSTS (18) ====================
    _r("[Ru(p-cymene)Cl2]2", "catalyst", "catalyst", 612.42, "", cas="52462-29-0", formula="C20H28Cl4Ru2"),
    _r("[Ru(bpy)3](PF6)2", "catalyst", "catalyst", 859.55, "", cas="60804-74-2", aliases=["ru(bpy)3(pf6)2"], formula="C30H24F12N6P2Ru"),
    _r("Ru(bpy)3Cl2·6H2O", "catalyst", "catalyst", 748.62, "", cas="50525-27-4", formula="C30H36Cl2N6O6Ru"),
    _r("[Cp*RhCl2]2", "catalyst", "catalyst", 618.08, "", cas="12354-85-7", formula="C20H30Cl4Rh2"),
    _r("RhCl(PPh3)3", "catalyst", "catalyst", 925.22, "", cas="14694-95-2", aliases=["wilkinson catalyst"], formula="C54H45ClP3Rh"),
    _r("[Rh(nbd)Cl]2", "catalyst", "catalyst", 461.00, "", cas="12257-42-0", formula="C14H16Cl2Rh2"),
    _r("[Cp*IrCl2]2", "catalyst", "catalyst", 796.70, "", cas="12354-84-6", formula="C20H30Cl4Ir2"),
    _r("Ir(ppy)3", "catalyst", "catalyst", 654.78, "", cas="94928-86-6", formula="C33H24IrN3"),
    _r("[Ir(ppy)2(dtbbpy)]PF6", "catalyst", "catalyst", 913.95, "", cas="676525-77-2", formula="C40H40F6IrN4P"),
    _r("[Ir(dF(CF3)ppy)2(dtbbpy)]PF6", "catalyst", "catalyst", 1121.91, "", cas="870987-63-6", aliases=["ir photocatalyst"], formula="C42H34F16IrN4P"),
    _r("4CzIPN", "catalyst", "catalyst", 788.90, "", cas="1416881-52-1", formula="C56H32N6"),
    _r("Eosin Y", "catalyst", "catalyst", 647.89, "", cas="15086-94-9", formula="C20H8Br4O5"),
    _r("PtCl2", "catalyst", "catalyst", 265.99, "Cl[Pt]Cl", cas="10025-65-7", formula="Cl2Pt"),
    _r("PtO2", "catalyst", "catalyst", 227.08, "O=[Pt]=O", cas="1314-15-4", aliases=["adams catalyst"], formula="O2Pt"),
    _r("AuCl", "catalyst", "catalyst", 232.42, "Cl[Au]", cas="10294-29-8", formula="AuCl"),
    _r("AuCl3", "catalyst", "catalyst", 303.33, "Cl[Au](Cl)Cl", cas="13453-07-1", formula="AuCl3"),
    _r("AuCl(PPh3)", "catalyst", "catalyst", 494.71, "", cas="14243-64-2", formula="C18H15AuClP"),
    _r("IPrAuCl", "catalyst", "catalyst", 621.01, "", cas="852445-83-1", formula="C27H36AuClN2"),

    # ==================== EARLY / LANTHANIDE / LEWIS ACIDS / Ag SALTS (21) ====================
    _r("Cp2TiCl2", "catalyst", "catalyst", 248.96, "", cas="1271-19-8", formula="C10H10Cl2Ti"),
    _r("Ti(OiPr)4", "catalyst", "catalyst", 284.22, "", 0.960, cas="546-68-9", formula="C12H28O4Ti"),
    _r("Cp2ZrCl2", "catalyst", "catalyst", 292.32, "", cas="1291-32-3", formula="C10H10Cl2Zr"),
    _r("ZrCl4", "catalyst", "acid", 233.04, "Cl[Zr](Cl)(Cl)Cl", cas="10026-11-6", formula="Cl4Zr"),
    _r("CeCl3", "catalyst", "acid", 246.48, "Cl[Ce](Cl)Cl", cas="7790-86-5", formula="CeCl3"),
    _r("La(OTf)3", "catalyst", "acid", 586.11, "", cas="52093-26-2", formula="C3F9LaO9S3"),
    _r("Yb(OTf)3", "catalyst", "acid", 620.25, "", cas="54761-04-5", formula="C3F9O9S3Yb"),
    _r("Y(OTf)3", "catalyst", "acid", 536.11, "", cas="52093-30-8", formula="C3F9O9S3Y"),
    _r("InCl3", "catalyst", "acid", 221.18, "Cl[In](Cl)Cl", cas="10025-82-8", formula="Cl3In"),
    _r("In(OTf)3", "catalyst", "acid", 562.03, "", cas="128008-30-0", formula="C3F9InO9S3"),
    _r("Bi(OTf)3", "catalyst", "acid", 656.19, "", cas="88189-03-1", formula="C3BiF9O9S3"),
    _r("GaCl3", "catalyst", "acid", 176.08, "Cl[Ga](Cl)Cl", cas="13450-90-3", formula="Cl3Ga"),
    _r("B(C6F5)3", "catalyst", "acid", 511.98, "", cas="1109-15-5", aliases=["bcf"], formula="C18BF15"),
    _r("SnCl2", "catalyst", "reagent", 189.62, "Cl[Sn]Cl", cas="7772-99-8", formula="Cl2Sn"),
    _r("SnCl4", "catalyst", "acid", 260.52, "Cl[Sn](Cl)(Cl)Cl", 2.226, cas="7646-78-8", formula="Cl4Sn"),
    _r("Zn(OTf)2", "catalyst", "acid", 363.53, "", cas="54010-75-2", formula="C2F6O6S2Zn"),
    _r("MgBr2·OEt2", "catalyst", "acid", 258.23, "", cas="29858-07-9", formula="C4H10Br2MgO"),
    _r("AgF", "catalyst", "additive", 126.87, "[Ag]F", cas="7775-41-9", formula="AgF"),
    _r("AgOAc", "catalyst", "additive", 166.91, "CC(=O)O[Ag]", cas="563-63-3", formula="C2H3AgO2"),
    _r("AgPF6", "catalyst", "additive", 252.83, "", cas="26042-63-7", formula="AgF6P"),
    _r("AgNTf2", "catalyst", "additive", 388.01, "", cas="189114-61-2", formula="C2AgF6NO4S2"),

    # ==================== EXTRA LIGANDS, OXIDANTS, SILANES & ADDITIVES (22) ====================
    _r("IPr·HCl", "ligand", "ligand", 425.05, "", cas="250285-32-6", formula="C27H37ClN2"),
    _r("IMes·HCl", "ligand", "ligand", 340.89, "", cas="141556-45-8", formula="C21H25ClN2"),
    _r("SIPr·HCl", "ligand", "ligand", 427.07, "", cas="258278-25-0", formula="C27H39ClN2"),
    _r("tBuXPhos", "ligand", "ligand", 424.64, "CC(C)c1cc(C(C)C)c(-c2ccccc2P(C(C)(C)C)C(C)(C)C)c(C(C)C)c1", cas="564483-19-8"),
    _r("CPhos", "ligand", "ligand", 436.61, "", cas="1028206-56-5", formula="C28H41N2P"),
    _r("QPhos", "ligand", "ligand", 710.75, "", cas="312959-24-3", formula="C46H59FeP"),
    _r("PivOH", "reagent", "additive", 102.13, "CC(C)(C)C(=O)O", cas="75-98-9", aliases=["pivalic acid"]),
    _r("CsOPiv", "base", "base", 234.03, "", cas="85909-33-7", formula="C5H9CsO2"),
    _r("KOPiv", "base", "base", 140.22, "", cas="19455-23-3", formula="C5H9KO2"),
    _r("PhI(OAc)2", "reagent", "reagent", 322.10, "CC(=O)O[I](OC(C)=O)c1ccccc1", cas="3240-34-4", aliases=["pida", "baib"]),
    _r("PhI(OTFA)2", "reagent", "reagent", 430.04, "", cas="2712-78-9", aliases=["pifa"], formula="C10H5F6IO4"),
    _r("NFSI", "reagent", "reagent", 315.34, "O=S(=O)(c1ccccc1)N(F)S(=O)(=O)c1ccccc1", cas="133745-75-2"),
    _r("K2S2O8", "reagent", "reagent", 270.32, "", cas="7727-21-1", aliases=["potassium persulfate"], formula="K2O8S2"),
    _r("Na2S2O8", "reagent", "reagent", 238.10, "", cas="7775-27-1", aliases=["sodium persulfate"], formula="Na2O8S2"),
    _r("TBHP (70% aq)", "reagent", "reagent", 90.12, "CC(C)(C)OO", 0.935, purity=70.0, cas="75-91-2", aliases=["tert-butyl hydroperoxide"]),
    _r("DTBP", "reagent", "reagent", 146.23, "CC(C)(C)OOC(C)(C)C", 0.794, cas="110-05-4", aliases=["di-tert-butyl peroxide"]),
    _r("Hantzsch ester", "reagent", "reagent", 253.29, "CCOC(=O)C1=C(C)NC(C)=C(C(=O)OCC)C1", cas="1149-23-1", aliases=["heh"]),
    _r("Et3SiH", "reagent", "reagent", 116.28, "CC[SiH](CC)CC", 0.728, cas="617-86-7", aliases=["triethylsilane"]),
    _r("PhSiH3", "reagent", "reagent", 108.21, "[SiH3]c1ccccc1", 0.868, cas="694-53-1", aliases=["phenylsilane"]),
    _r("HBpin", "reagent", "reagent", 127.98, "CC1(C)OBOC1(C)C", 0.882, cas="25015-63-8", aliases=["pinacolborane"]),
    _r("TBAB", "reagent", "additive", 322.37, "CCCC[N+](CCCC)(CCCC)CCCC.[Br-]", cas="1643-19-2", aliases=["n-bu4nbr"]),
    _r("TBAI", "reagent", "additive", 369.37, "CCCC[N+](CCCC)(CCCC)CCCC.[I-]", cas="311-28-4", aliases=["n-bu4ni"]),
]


def get_custom_reagents_path() -> Path:
    env_dir = os.environ.get("E_OPENOTE_DATA_DIR")
    if env_dir:
        base = Path(env_dir).expanduser().resolve()
    else:
        base = (PROJECT_ROOT / "data").resolve()
    base.mkdir(parents=True, exist_ok=True)
    return base / "custom_reagents.json"


def load_custom_reagents() -> list[dict]:
    path = get_custom_reagents_path()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for it in data:
                it["custom"] = True
            return data
    except Exception:
        pass
    return []


def save_custom_reagent(entry: dict) -> dict:
    clean = {
        "name": str(entry.get("name", "")).strip(),
        "aliases": [str(a).strip() for a in entry.get("aliases", []) if str(a).strip()],
        "category": str(entry.get("category") or "reagent").strip().lower(),
        "role": str(entry.get("role") or "reagent").strip().lower(),
        "smiles": str(entry.get("smiles") or "").strip(),
        "formula": str(entry.get("formula") or "").strip(),
        "mw": entry.get("mw"),
        "density_g_ml": entry.get("density_g_ml"),
        "molarity_m": entry.get("molarity_m"),
        "purity_pct": float(entry.get("purity_pct") if entry.get("purity_pct") is not None else 100.0),
        "cas": str(entry.get("cas") or "").strip(),
        "custom": True,
    }
    if not clean["name"]:
        raise ValueError("Custom reagent name cannot be empty.")

    items = load_custom_reagents()
    key = clean["name"].lower()
    updated = False
    for idx, existing in enumerate(items):
        if existing.get("name", "").strip().lower() == key:
            items[idx] = clean
            updated = True
            break
    if not updated:
        items.insert(0, clean)

    path = get_custom_reagents_path()
    path.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    return clean


def delete_custom_reagent(name: str) -> bool:
    key = (name or "").strip().lower()
    items = load_custom_reagents()
    kept = [it for it in items if it.get("name", "").strip().lower() != key]
    if len(kept) == len(items):
        return False
    get_custom_reagents_path().write_text(json.dumps(kept, indent=2, ensure_ascii=False), encoding="utf-8")
    return True


def all_reagents() -> list[dict]:
    """Return user custom entries first (overrides win), then built-in library."""
    custom = load_custom_reagents()
    custom_names = {c.get("name", "").strip().lower() for c in custom}
    builtin = [b for b in REAGENT_LIBRARY if b["name"].strip().lower() not in custom_names]
    return custom + builtin


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", (s or "").strip().lower())


def find_exact_reagent(query: str) -> Optional[dict]:
    """Case-insensitive exact match on reagent name or aliases (ignoring whitespace)."""
    q = _norm(query)
    if not q:
        return None
    for item in all_reagents():
        if _norm(item.get("name", "")) == q:
            return item
        for alias in item.get("aliases", []):
            if _norm(alias) == q:
                return item
    return None


def search_reagents(query: str = "", category: str = "", limit: int = 30) -> list[dict]:
    """Case-insensitive search across custom + built-in names, aliases, formula, CAS, SMILES."""
    q = (query or "").strip().lower()
    cat = (category or "").strip().lower()

    results: list[tuple[int, dict]] = []
    for item in all_reagents():
        if cat and item.get("category", "").lower() != cat:
            continue
        if not q:
            results.append((0 if item.get("custom") else 1, item))
            continue

        name_l = item.get("name", "").lower()
        cas_l = item.get("cas", "").lower()
        smiles_l = item.get("smiles", "").lower()
        formula_l = item.get("formula", "").lower()
        aliases_l = [a.lower() for a in item.get("aliases", [])]

        score: Optional[int] = None
        if name_l == q or q in aliases_l or cas_l == q or (formula_l and formula_l == q):
            score = 0
        elif name_l.startswith(q) or any(a.startswith(q) for a in aliases_l):
            score = 1
        elif q in name_l or any(q in a for a in aliases_l) or q in cas_l or (formula_l and q in formula_l):
            score = 2
        elif q in smiles_l:
            score = 3

        if score is not None:
            results.append((score, item))

    results.sort(key=lambda pair: (pair[0], 0 if pair[1].get("custom") else 1, pair[1].get("name", "").lower()))
    return [item for _, item in results[:limit]]
