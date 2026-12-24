import datetime as dt
import os
import sys
import tempfile
import unittest
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "worked-or-not", "scripts"))
import tables as X  # noqa: E402


def table(text, name="export.csv", **kw):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return X.Table(path, **kw)


def xlsx(path, rows):
    """A minimal workbook, the way exports are stored: numbers as numbers, texts inline, dates as day counts."""
    def cell(v):
        return f"<c><v>{v}</v></c>" if isinstance(v, (int, float)) else f'<c t="inlineStr"><is><t>{v}</t></is></c>'
    body = "".join("<row>" + "".join(cell(v) for v in r) + "</row>" for r in rows)
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {main} {rel}><sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                                 '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {main}><sheetData>{body}</sheetData></worksheet>")


class Numbers(unittest.TestCase):
    def test_ways_to_write_a_number(self):
        for text, value in (("1,234", 1234), ("1.234,5", 1234.5), ("1,234.5", 1234.5), ("12,5", 12.5), ("1 234", 1234), ("€1,200", 1200), ("12.5%", 12.5),
                            ("(12)", -12), ("−3", -3), ("1.234.567", 1234567), ("0,125", 0.125), ("n/a", None), ("", None), ("abc", None), ("12 of 30", None)):
            self.assertEqual(X.number(text), value, text)


class Dates(unittest.TestCase):
    def test_ways_to_write_a_date(self):
        want = dt.date(2027, 3, 1)
        for text in ("2027-03-01", "2027-03-01T00:00:00Z", "20270301", "01.03.2027", "1 March 2027", "Mar 1, 2027", "2027-W09", "Mar 2027", "2027-03", "2027/3/1"):
            self.assertEqual(X.date(text), want, text)
        self.assertEqual(X.date("03/01/2027", "mdy"), want)
        self.assertEqual(X.date("46447", serial=True), want)
        self.assertIsNone(X.date("46447"))
        self.assertIsNone(X.date("31.02.2027"))

    def test_day_or_month_first(self):
        self.assertEqual(X.date_order(["03/01/2027", "03/15/2027"]), ("mdy", True))
        self.assertEqual(X.date_order(["01/03/2027", "15/03/2027"]), ("dmy", True))
        self.assertEqual(X.date_order(["01/03/2027", "08/03/2027"]), ("dmy", False))   # nobody can tell
        self.assertEqual(X.date_order(["01.03.2027", "08.03.2027"]), ("dmy", True))


class Files(unittest.TestCase):
    def test_title_lines_and_totals_are_left_out(self):
        t = table("# Report: sessions\n# 1 Mar to 15 Mar\nweek;area;visits\n2027-03-01;North;1.200,5\n2027-03-08;North;900\n2027-03-15;North;950\nTotal;;3050\n")
        self.assertEqual(t.header, ["week", "area", "visits"])
        self.assertEqual(len(t.rows), 3)
        self.assertEqual(t.date_columns, ["week"])
        self.assertEqual(t.numeric, ["visits"])

    def test_people_never_get_in(self):
        t = table("week,area,orders,customer email,Sales rep,user_id,first name,comment,driver minutes,account manager\n"
                  "2027-03-01,North,12,a@x.example,Ina,881,Bo,\"Rang three times, wants a refund and an apology by Friday\",400,Al\n"
                  "2027-03-08,North,14,b@x.example,Ole,882,Cy,\"Lovely service, will certainly come back again next spring\",410,Al\n")
        self.assertEqual(t.header, ["week", "area", "orders", "driver minutes"])
        self.assertEqual(len(t.dropped), 6)
        self.assertNotIn("Ina", str(t.rows))

    def test_an_email_in_a_harmless_column(self):
        t = table("week,who,orders\n2027-03-01,a@x.example,2\n2027-03-08,b@x.example,3\n")
        self.assertEqual(t.dropped, ["who"])

    def test_a_customer_group_stays(self):
        t = table("week,customer type,orders\n" + "".join(f"2027-03-{d:02d},{g},5\n" for d in (1, 8, 15) for g in ("small", "large")))
        self.assertIn("customer type", t.header)

    def test_excel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.xlsx")
            xlsx(path, [["Week", "Area", "Share"], [46447, "North", 0.125], [46454, "South", 0.5]])
            t = X.Table(path)
        self.assertEqual(t.day(t.rows[0], "Week"), dt.date(2027, 3, 1))
        self.assertEqual(X.number(t.rows[0]["Share"]), 0.125)

    def test_an_empty_file(self):
        with self.assertRaises(ValueError):
            table("\n\n")


if __name__ == "__main__":
    unittest.main()
