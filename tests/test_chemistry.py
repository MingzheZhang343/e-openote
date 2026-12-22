import unittest
from pathlib import Path

from backend import chemistry
from backend.models import Experiment, ProductRow, ReagentRow

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class TestChemistry(unittest.TestCase):
    def test_parse_smiles_4bromoanisole(self):
        res = chemistry.parse_structure(smiles="COc1ccc(Br)cc1")
        self.assertTrue(res["valid"])
        self.assertEqual(res["formula"], "C7H7BrO")
        self.assertAlmostEqual(res["mw"], 187.03, places=1)
        self.assertIn("<svg", res["svg"])
        self.assertIn("V2000", res["molblock"])

        # Round-trip molblock parse
        res2 = chemistry.parse_structure(molblock=res["molblock"])
        self.assertTrue(res2["valid"])
        self.assertEqual(res2["canonical_smiles"], res["canonical_smiles"])

    def test_cdxml_import_and_export_roundtrip(self):
        cdxml_text = (EXAMPLES / "demo_4bromoanisole.cdxml").read_text(encoding="utf-8")
        frags = chemistry.parse_cdxml_to_mols(cdxml_text)
        self.assertEqual(len(frags), 1)
        self.assertEqual(frags[0]["formula"], "C7H7BrO")

        exp = Experiment(
            id="EXP-CDXML",
            title="Roundtrip Test",
            reagents=[
                ReagentRow(name="4-Bromoanisole", role="reactant", smiles="COc1ccc(Br)cc1", is_limiting=True),
                ReagentRow(name="Phenylboronic acid", role="reactant", smiles="OB(O)c1ccccc1"),
            ],
            products=[ProductRow(name="4-Methoxybiphenyl", smiles="COc1ccc(-c2ccccc2)cc1")],
        )
        exported = chemistry.export_experiment_cdxml(exp)
        self.assertIn("<CDXML", exported)
        parsed = chemistry.parse_cdxml_to_mols(exported)
        self.assertEqual(len(parsed), 3)
        formulas = {p["formula"] for p in parsed}
        self.assertIn("C7H7BrO", formulas)
        self.assertIn("C13H12O", formulas)

    def test_reaction_svg(self):
        svg = chemistry.render_reaction_svg(
            reagent_smiles=["COc1ccc(Br)cc1", "OB(O)c1ccccc1"],
            product_smiles=["COc1ccc(-c2ccccc2)cc1"],
            top_text="Pd(PPh3)4 (5 mol%), K2CO3",
            bottom_text="1,4-dioxane/H2O, 85 °C, 12 h",
        )
        self.assertIn("<svg", svg)
        self.assertIn("Pd(PPh3)4", svg)

    def test_resolve_bases_and_metal_catalysts(self):
        cases = [
            ("K2CO3", 138.21, 1.0),
            ("Cs2CO3", 325.82, 1.0),
            ("Pd(PPh3)4", 1155.56, 1.0),
            ("Pd(OAc)2", 224.51, 1.0),
            ("Pd2(dba)3", 915.72, 1.5),
            ("PdCl2(PPh3)2", 701.90, 1.5),
            ("NiCl2(dme)", 219.72, 1.5),
            ("Co(OAc)2·4H2O", 249.08, 1.5),
            ("Cu(OTf)2", 361.68, 1.5),
            ("FeCl3·6H2O", 270.30, 1.5),
            ("[Ir(ppy)2(dtbbpy)]PF6", 913.95, 2.0),
            ("XPhos Pd G3", 846.39, 1.0),
        ]
        for query, expected_mw, tol in cases:
            with self.subTest(query=query):
                res = chemistry.resolve_chemical_input(query)
                self.assertTrue(res["valid"], f"Failed to resolve {query}: {res}")
                self.assertAlmostEqual(res["mw"], expected_mw, delta=tol)
                self.assertIn("<svg", res["svg"])

        # Pure organic SMILES should still resolve as RDKit SMILES (not formula-only)
        org = chemistry.resolve_chemical_input("COc1ccc(Br)cc1")
        self.assertTrue(org["valid"])
        self.assertFalse(org.get("is_formula_only", False))
        self.assertEqual(org["formula"], "C7H7BrO")

    def test_hand_drawn_pd_catalyst_molblock(self):
        # V2000 Molblock for Pd(Cl)2(P)2 drawn on the 2D canvas
        mb = """e-openote sketcher
  e-openote2D

  5  4  0  0  0  0  0  0  0  0999 V2000
    0.0000    0.0000    0.0000 Pd  0  0  0  0  0  0  0  0  0  0  0  0
    1.5000    0.0000    0.0000 Cl  0  0  0  0  0  0  0  0  0  0  0  0
   -1.5000    0.0000    0.0000 Cl  0  0  0  0  0  0  0  0  0  0  0  0
    0.0000    1.5000    0.0000 P   0  0  0  0  0  0  0  0  0  0  0  0
    0.0000   -1.5000    0.0000 P   0  0  0  0  0  0  0  0  0  0  0  0
  1  2  1  0  0  0  0
  1  3  1  0  0  0  0
  1  4  1  0  0  0  0
  1  5  1  0  0  0  0
M  END
"""
        res = chemistry.parse_structure(molblock=mb)
        self.assertTrue(res["valid"], f"Failed organometallic molblock: {res}")
        self.assertIn("Pd", res["formula"])
        self.assertIn("<svg", res["svg"])


if __name__ == "__main__":
    unittest.main()
