import unittest
from pathlib import Path

from backend.nmr_parser import parse_nmr_file, parse_nmr_text

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class TestNMRParser(unittest.TestCase):
    def test_parse_demo_csv(self):
        data = parse_nmr_file(EXAMPLES / "demo_1h_nmr_4methoxybiphenyl.csv")
        self.assertEqual(data["nucleus"], "1H")
        self.assertEqual(data["solvent"], "CDCl3")
        self.assertAlmostEqual(data["frequency_mhz"], 400.0, places=1)
        # Descending ppm convention
        self.assertGreater(data["ppm"][0], data["ppm"][-1])
        peak_ppms = [p["ppm"] for p in data["peaks"]]
        self.assertTrue(any(abs(p - 3.85) < 0.03 for p in peak_ppms))
        self.assertTrue(any(abs(p - 7.55) < 0.05 for p in peak_ppms))

    def test_parse_jcamp_dx(self):
        jdx = """##TITLE=Synthetic JCAMP Test
##JCAMP-DX=5.00
##.OBSERVE NUCLEUS=^1H
##.OBSERVE FREQUENCY=500.0
##.SOLVENT NAME=DMSO-d6
##FIRSTX=10.0
##LASTX=0.0
##NPOINTS=11
##XFACTOR=1.0
##YFACTOR=1.0
##XYDATA=(X++(Y..))
10.0 1 2 5 40 3 2 90 10 2 1 0
##END=
"""
        data = parse_nmr_text(jdx, fmt="jdx", title="JCAMP")
        self.assertEqual(data["format"], "jcamp-dx")
        self.assertEqual(data["solvent"], "DMSO-d6")
        self.assertAlmostEqual(data["frequency_mhz"], 500.0, places=1)
        self.assertGreater(data["ppm"][0], data["ppm"][-1])
        self.assertTrue(len(data["peaks"]) >= 1)


if __name__ == "__main__":
    unittest.main()
