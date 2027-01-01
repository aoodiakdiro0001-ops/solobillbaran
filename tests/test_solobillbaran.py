import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import solobillbaran as sb


class TestSoloBillBaran(unittest.TestCase):
    def test_log_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = sb.get_conn(Path(tmp) / "db.sqlite")
            try:
                sb.add_entry(conn, "Acme", "API", 2.5, 80.0, "Endpoints", "2027-01-01")
                sb.add_entry(conn, "Acme", "API", 1.0, 80.0, "Internal sync", "2027-01-01", billable=False)
                s = sb.summarize(conn)
                self.assertEqual(s["Acme"]["unbilled_hours"], 2.5)
                self.assertEqual(s["Acme"]["unbilled_amount"], 200.0)
            finally:
                conn.close()

    def test_invoice_html_escapes_and_marks_billed(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = sb.get_conn(Path(tmp) / "db.sqlite")
            out = Path(tmp) / "inv.html"
            try:
                sb.add_entry(conn, "Beta", "Web", 3.0, 100.0, "<script>alert(1)</script>", "2027-01-01")
                meta = sb.generate_invoice(
                    conn,
                    client="Beta",
                    out_path=out,
                    invoice_no="INV-2027-001",
                    currency="EUR",
                    tax_pct=10.0,
                    seller_name="Baran Studio",
                    mark_billed=True,
                )
                self.assertEqual(meta["subtotal"], 300.0)
                self.assertEqual(meta["tax"], 30.0)
                self.assertEqual(meta["total"], 330.0)
                text = out.read_text(encoding="utf-8")
                self.assertNotIn("<script>alert(1)</script>", text)
                self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", text)
                self.assertEqual(sb.fetch_entries(conn, "Beta", unbilled_only=True), [])
            finally:
                conn.close()

    def test_export_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = sb.get_conn(Path(tmp) / "db.sqlite")
            out = Path(tmp) / "entries.csv"
            try:
                sb.add_entry(conn, "Gamma", "CLI", 4.0, 50.0, "Refactor", "2027-01-01")
                n = sb.export_csv(conn, out)
                self.assertEqual(n, 1)
                with out.open(encoding="utf-8") as fh:
                    rows = list(csv.DictReader(fh))
                self.assertEqual(rows[0]["amount"], "200.0")
            finally:
                conn.close()

    def test_invalid_hours_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = sb.get_conn(Path(tmp) / "db.sqlite")
            try:
                with self.assertRaises(ValueError):
                    sb.add_entry(conn, "Acme", "X", 0, 50)
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
