import unittest

from backend.models import Experiment, ProductRow, ReagentRow, SolventRow
from backend.stoichiometry import recalculate_experiment


class TestStoichiometry(unittest.TestCase):
    def _suzuki_base(self, scale_mmol: float = 1.0) -> Experiment:
        return Experiment(
            id="TEST-001",
            title="Suzuki benchmark",
            reagents=[
                ReagentRow(
                    name="4-Bromoanisole",
                    role="reactant",
                    mw=187.03,
                    density_g_ml=1.494,
                    is_limiting=True,
                    mmol=scale_mmol,
                    input_mode="mmol",
                ),
                ReagentRow(
                    name="Phenylboronic acid",
                    role="reactant",
                    mw=121.93,
                    equiv=1.2,
                    input_mode="equiv",
                ),
                ReagentRow(
                    name="Pd(PPh3)4",
                    role="catalyst",
                    mw=1155.56,
                    equiv=0.05,
                    input_mode="equiv",
                ),
                ReagentRow(
                    name="K2CO3",
                    role="base",
                    mw=138.21,
                    equiv=2.0,
                    input_mode="equiv",
                ),
            ],
            solvents=[
                SolventRow(name="1,4-Dioxane", mode="concentration", target_concentration_m=0.25),
                SolventRow(name="Water", mode="ml_per_mmol", ml_per_mmol=1.0),
            ],
            products=[
                ProductRow(name="4-Methoxybiphenyl", mw=184.23, stoich_coeff=1.0, actual_mass_mg=162.1),
            ],
        )

    def test_suzuki_hand_verified(self):
        calc = recalculate_experiment(self._suzuki_base(1.0))
        r0, r1, r2, r3 = calc.reagents
        self.assertAlmostEqual(r0.mass_mg, 187.03, places=2)
        self.assertAlmostEqual(r0.volume_ml, 0.1252, places=3)
        self.assertAlmostEqual(r1.mass_mg, 146.316, places=2)
        self.assertAlmostEqual(r2.mass_mg, 57.778, places=2)
        self.assertAlmostEqual(r3.mass_mg, 276.42, places=2)
        self.assertAlmostEqual(calc.solvents[0].volume_ml, 4.0, places=2)
        self.assertAlmostEqual(calc.solvents[1].volume_ml, 1.0, places=2)
        self.assertAlmostEqual(calc.total_solvent_ml, 5.0, places=2)
        self.assertAlmostEqual(calc.overall_concentration_m, 0.2, places=3)
        self.assertAlmostEqual(calc.products[0].isolated_yield_pct, 87.99, places=1)
        self.assertEqual(calc.warnings, [])

    def test_scale_up_5x(self):
        calc = recalculate_experiment(self._suzuki_base(5.0))
        self.assertAlmostEqual(calc.reagents[0].mass_mg, 187.03 * 5, places=2)
        self.assertAlmostEqual(calc.reagents[1].mass_mg, 146.316 * 5, places=2)
        self.assertAlmostEqual(calc.solvents[0].volume_ml, 20.0, places=2)
        self.assertAlmostEqual(calc.solvents[1].volume_ml, 5.0, places=2)
        self.assertAlmostEqual(calc.overall_concentration_m, 0.2, places=3)

    def test_purity_correction(self):
        exp = Experiment(
            id="TEST-PURITY",
            reagents=[
                ReagentRow(name="Substrate", mw=100.0, is_limiting=True, mmol=1.0, input_mode="mmol"),
                ReagentRow(name="NaH (60%)", mw=24.0, equiv=1.0, purity_pct=60.0, input_mode="equiv"),
            ],
        )
        calc = recalculate_experiment(exp)
        self.assertAlmostEqual(calc.reagents[1].mass_mg, 40.0, places=2)

    def test_molarity_solution_volume(self):
        exp = Experiment(
            id="TEST-MOL",
            reagents=[
                ReagentRow(name="Substrate", mw=100.0, is_limiting=True, mmol=1.0, input_mode="mmol"),
                ReagentRow(name="n-BuLi", mw=64.06, equiv=2.5, molarity_m=2.5, input_mode="equiv"),
            ],
        )
        calc = recalculate_experiment(exp)
        self.assertAlmostEqual(calc.reagents[1].volume_ml, 1.0, places=3)

    def test_warnings_mass_balance_and_over_yield(self):
        exp = Experiment(
            id="TEST-WARN",
            reagents=[ReagentRow(name="SM", mw=100.0, is_limiting=True, mmol=1.0, input_mode="mmol")],
            products=[
                ProductRow(name="Over", mw=100.0, actual_mass_mg=115.0),
                ProductRow(name="LowMB", mw=100.0, nmr_yield_pct=40.0, rsm_pct=20.0),
            ],
        )
        calc = recalculate_experiment(exp)
        self.assertTrue(any(">105%" in w for w in calc.warnings))
        self.assertTrue(any("<70%" in w for w in calc.warnings))


if __name__ == "__main__":
    unittest.main()
