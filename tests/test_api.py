import base64
import io
import os
import re
import tempfile
import unittest
import zlib
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from backend import exporters
from backend.main import app
from backend.models import Experiment, ProductRow, ReagentRow, SolventRow


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decompress ASCII85+Flate streams in a ReportLab PDF and extract literal text strings."""
    chunks: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\n?endstream", pdf_bytes, flags=re.S):
        raw = m.group(1)
        data = None
        for decoder in (
            lambda b: zlib.decompress(base64.a85decode(b.strip(), adobe=True)),
            zlib.decompress,
        ):
            try:
                data = decoder(raw)
                break
            except Exception:
                continue
        if data is None:
            continue
        text = data.decode("latin-1", errors="ignore")
        # Extract PDF string literals inside Tj / TJ operators
        for lit in re.finditer(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)", text):
            s = lit.group(1)
            s = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
            chunks.append(s)
    return "".join(chunks)


class TestAPI(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_env = os.environ.get("E_OPENOTE_DATA_DIR")
        os.environ["E_OPENOTE_DATA_DIR"] = self._tmp.name
        self.client_ctx = TestClient(app)
        self.client = self.client_ctx.__enter__()

    def tearDown(self):
        self.client_ctx.__exit__(None, None, None)
        if self._prev_env is None:
            os.environ.pop("E_OPENOTE_DATA_DIR", None)
        else:
            os.environ["E_OPENOTE_DATA_DIR"] = self._prev_env
        self._tmp.cleanup()

    def test_full_api_workflow(self):
        # Health & demo seeding
        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json()["version"], "1.0.4")
        self.assertGreaterEqual(h.json()["experiments_count"], 2)
        self.assertGreaterEqual(h.json()["reagents_count"], 240)

        # Verify no-store cache headers on HTML and static JS
        idx_res = self.client.get("/")
        self.assertEqual(idx_res.status_code, 200)
        self.assertIn("no-store", idx_res.headers.get("cache-control", ""))
        js_res = self.client.get("/static/js/mol-editor.js")
        self.assertEqual(js_res.status_code, 200)
        self.assertIn("no-store", js_res.headers.get("cache-control", ""))

        exps = self.client.get("/api/experiments").json()
        ids = {e["id"] for e in exps}
        self.assertIn("EXP-2026-001", ids)

        # Reagent search
        r = self.client.get("/api/reagents?q=thf")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(any(it["name"] == "THF" for it in r.json()))

        # Chem parse
        cp = self.client.post("/api/chem/parse", json={"smiles": "COc1ccc(Br)cc1"})
        self.assertEqual(cp.status_code, 200)
        self.assertTrue(cp.json()["valid"])

        # Chem resolve (bases & metal catalysts)
        for q in ("K2CO3", "Pd(PPh3)4", "Pd2(dba)3", "Cu(OTf)2", "NiCl2(dme)", "XPhos Pd G3"):
            rv = self.client.post("/api/chem/resolve", json={"query": q})
            self.assertEqual(rv.status_code, 200)
            self.assertTrue(rv.json()["valid"], f"Resolve failed for {q}: {rv.json()}")

        # Custom reagent library save / search / delete (isolated in temp E_OPENOTE_DATA_DIR)
        cr = self.client.post("/api/reagents/custom", json={
            "name": "MyCustomPdCat",
            "category": "catalyst",
            "role": "catalyst",
            "formula": "C20H20Cl2Pd",
            "mw": 437.70,
        })
        self.assertEqual(cr.status_code, 201)
        sr = self.client.get("/api/reagents?q=MyCustomPdCat")
        self.assertEqual(sr.status_code, 200)
        self.assertTrue(any(it["name"] == "MyCustomPdCat" and it.get("custom") for it in sr.json()))
        dr = self.client.delete("/api/reagents/custom/MyCustomPdCat")
        self.assertEqual(dr.status_code, 200)

        # Create -> Get -> Update -> Duplicate -> Delete
        created = self.client.post("/api/experiments", json={
            "title": "API Test Rxn",
            "reagents": [{"name": "4-Bromoanisole", "mw": 187.03, "is_limiting": True, "mmol": 2.0, "input_mode": "mmol"}],
            "products": [{"name": "Product", "mw": 200.0, "actual_mass_mg": 360.0}],
        })
        self.assertEqual(created.status_code, 201)
        new_id = created.json()["id"]
        self.assertAlmostEqual(created.json()["products"][0]["isolated_yield_pct"], 90.0, places=1)

        # TLC SVG save
        tlc_save = self.client.post(f"/api/experiments/{new_id}/tlc/tlc_1/svg", json={"svg": "<svg></svg>"})
        self.assertEqual(tlc_save.status_code, 200)

        # Attachment upload & NMR endpoint
        nmr_bytes = b"# Nucleus: 1H\n# Frequency: 400\nppm,intensity\n8.0,1.0\n7.5,25.0\n7.0,1.0\n3.8,80.0\n1.0,1.0\n"
        att_res = self.client.post(
            f"/api/experiments/{new_id}/attachments",
            files={"file": ("test_nmr.csv", nmr_bytes, "text/csv")},
            data={"category": "1H NMR", "notes": "test"},
        )
        self.assertEqual(att_res.status_code, 201)
        att_id = att_res.json()["id"]
        nmr_json = self.client.get(f"/api/experiments/{new_id}/attachments/{att_id}/nmr")
        self.assertEqual(nmr_json.status_code, 200)
        self.assertTrue(len(nmr_json.json()["peaks"]) >= 2)

        # CDXML upload & export
        cdxml_sample = Path(__file__).resolve().parent.parent / "examples" / "demo_4bromoanisole.cdxml"
        up_cdxml = self.client.post(
            "/api/chem/upload-cdxml",
            files={"file": ("demo.cdxml", cdxml_sample.read_bytes(), "application/xml")},
        )
        self.assertEqual(up_cdxml.status_code, 200)
        self.assertEqual(up_cdxml.json()["count"], 1)

        exp_cdxml = self.client.get("/api/experiments/EXP-2026-001/export/cdxml")
        self.assertEqual(exp_cdxml.status_code, 200)
        self.assertIn(b"<CDXML", exp_cdxml.content)

        # Master Excel export
        xlsx_res = self.client.get("/api/export/excel")
        self.assertEqual(xlsx_res.status_code, 200)
        wb = load_workbook(io.BytesIO(xlsx_res.content))
        self.assertIn("Master_Log", wb.sheetnames)
        self.assertIn("Stoichiometry_Details", wb.sheetnames)
        self.assertGreaterEqual(wb["Master_Log"].max_row, 4)

        # Master CSV export
        csv_res = self.client.get("/api/export/csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("EXP-2026-001", csv_res.text)

        # PDF export (including AI-readable SMILES & Reaction SMILES)
        pdf_res = self.client.get("/api/experiments/EXP-2026-001/export/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))
        pdf_text = _extract_pdf_text(pdf_res.content)
        for token in (
            "Chemical Structures",
            "Reaction SMILES",
            "COc1ccc(Br)cc1",
            "OB(O)c1ccccc1",
            "[K+].[K+].[O-]C([O-])=O",
            "C1COCCO1",
            "COc1ccc(-c2ccccc2)cc1",
        ):
            with self.subTest(pdf_token=token):
                self.assertIn(token, pdf_text)

        # Duplicate & delete cleanup
        dup = self.client.post(f"/api/experiments/{new_id}/duplicate")
        self.assertEqual(dup.status_code, 201)
        self.assertEqual(self.client.delete(f"/api/experiments/{dup.json()['id']}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/experiments/{new_id}").status_code, 200)

    def test_pdf_smiles_edge_cases(self):
        # Empty SMILES should render cleanly without the AI-readable SMILES section
        empty_exp = Experiment(
            id="EXP-TEST-EMPTY",
            title="No SMILES Reaction",
            reagents=[ReagentRow(name="Mystery Salt", is_limiting=True, mw=100.0, mmol=1.0)],
            products=[ProductRow(name="Unknown Product", mw=100.0)],
        )
        pdf_empty = exporters.export_experiment_pdf(empty_exp)
        self.assertTrue(pdf_empty.startswith(b"%PDF"))
        self.assertNotIn("Reaction SMILES", _extract_pdf_text(pdf_empty))

        # Very long SMILES and XML-special characters (<, >, &) should not crash ReportLab
        long_smiles = "C" * 160 + "O"
        edge_exp = Experiment(
            id="EXP-TEST-EDGE",
            title="Long SMILES & Special Chars <test>",
            reagents=[
                ReagentRow(name="Base & <Additive>", role="reactant", is_limiting=True, smiles=long_smiles, mw=200.0, mmol=1.0),
            ],
            solvents=[SolventRow(name="THF", smiles="C1CCOC1", mode="fixed_ml", volume_ml=5.0)],
            products=[ProductRow(name="Prod <1>", smiles="CC(=O)Oc1ccccc1C(=O)O", mw=180.16)],
        )
        pdf_edge = exporters.export_experiment_pdf(edge_exp)
        self.assertTrue(pdf_edge.startswith(b"%PDF"))
        edge_text = _extract_pdf_text(pdf_edge)
        self.assertIn("Reaction SMILES", edge_text)
        self.assertIn("C1CCOC1", edge_text)
        self.assertIn("CC(=O)Oc1ccccc1C(=O)O", edge_text)
        self.assertIn(long_smiles, edge_text)

    def test_tlc_cam_and_spot_color_note(self):
        created = self.client.post("/api/experiments", json={
            "title": "CAM TLC Test",
            "tlc_plates": [
                {
                    "id": "tlc_cam_1",
                    "title": "CAM Check",
                    "eluent": "PE : EA = 4 : 1",
                    "visualization": "CAM",
                    "lanes": [
                        {
                            "id": "ln_1",
                            "label": "Rxn",
                            "spots": [
                                {
                                    "id": "sp_1",
                                    "rf": 0.42,
                                    "label": "Prod",
                                    "color": "#7e22ce",
                                    "color_note": "bright violet",
                                }
                            ],
                        }
                    ],
                }
            ],
        })
        self.assertEqual(created.status_code, 201)
        exp_id = created.json()["id"]

        fetched = self.client.get(f"/api/experiments/{exp_id}")
        self.assertEqual(fetched.status_code, 200)
        plate = fetched.json()["tlc_plates"][0]
        self.assertEqual(plate["visualization"], "CAM")
        spot = plate["lanes"][0]["spots"][0]
        self.assertEqual(spot["color"], "#7e22ce")
        self.assertEqual(spot["color_note"], "bright violet")

        pdf_res = self.client.get(f"/api/experiments/{exp_id}/export/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))
        pdf_text = _extract_pdf_text(pdf_res.content)
        self.assertIn("CAM", pdf_text)
        self.assertIn("bright violet", pdf_text)

        self.assertEqual(self.client.delete(f"/api/experiments/{exp_id}").status_code, 200)

    def test_frontend_dom_ids_and_assets(self):
        import re

        frontend = Path(__file__).resolve().parent.parent / "frontend"
        index_html = (frontend / "index.html").read_text(encoding="utf-8")
        mol_js = (frontend / "js" / "mol-editor.js").read_text(encoding="utf-8")
        stoich_js = (frontend / "js" / "stoichiometry.js").read_text(encoding="utf-8")
        tlc_js = (frontend / "js" / "tlc-drawer.js").read_text(encoding="utf-8")
        app_js = (frontend / "js" / "app.js").read_text(encoding="utf-8")
        styles_css = (frontend / "css" / "styles.css").read_text(encoding="utf-8")

        for sym in ("isTransientNumericInput", "bindNumericInput", "syncValues"):
            with self.subTest(stoich_symbol=sym):
                self.assertIn(sym, stoich_js)
        self.assertIn("StoichUI.syncValues", app_js)

        for sym in ("CAM", "Anisaldehyde", "SPOT_COLOR_PRESETS", "sp-color-picker", "sp-color-note"):
            with self.subTest(tlc_symbol=sym):
                self.assertIn(sym, tlc_js)

        required_ids = [
            "sketcher-query",
            "sketcher-resolve",
            "metal-palette",
            "sketcher-custom-atom",
            "sketcher-set-atom",
            "sketcher-pt-toggle",
            "sketcher-pt-drawer",
            "sketcher-save-lib",
            "sketcher-formula-preview",
            "sketcher-draw-manually",
            "active-atom-badge",
        ]
        for dom_id in required_ids:
            with self.subTest(dom_id=dom_id):
                self.assertIn(f'id="{dom_id}"', index_html)
                self.assertIn(dom_id, mol_js)

        ac_m = re.search(r"\.autocomplete-menu\s*\{[^}]*z-index:\s*(\d+)", styles_css)
        modal_m = re.search(r"\.modal\s*\{[^}]*z-index:\s*(\d+)", styles_css)
        toast_m = re.search(r"\.toast\s*\{[^}]*z-index:\s*(\d+)", styles_css)
        self.assertIsNotNone(ac_m)
        self.assertIsNotNone(modal_m)
        self.assertIsNotNone(toast_m)
        self.assertGreater(int(ac_m.group(1)), int(modal_m.group(1)))
        self.assertGreater(int(toast_m.group(1)), int(modal_m.group(1)))


if __name__ == "__main__":
    unittest.main()
