(
    '\n'
    "Tests d'évaluation de l'offre JOB-BI-001.\n"
    "Ces tests appartiennent à l'évaluateur, pas à l'étudiante : ils sont copiés à\n"
    "côté de son code au moment de l'exécution isolée.\n"
    "L'import du code de l'étudiante se fait dans chaque test, pour que le total\n"
    "reste de 10 même si son code plante à l'import.\n"
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import importlib
import os
import sqlite3
import tempfile
import unittest


def sp():
    return importlib.import_module("student_project")


def make_db():
    """Base temporaire : 3 étudiants, dont un sans note (LEFT JOIN -> None)."""
    path = os.path.join(tempfile.mkdtemp(), "demo.db")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE students (id INTEGER, name TEXT)")
    conn.execute("CREATE TABLE grades (student_id INTEGER, grade REAL)")
    conn.executemany("INSERT INTO students VALUES (?, ?)",
                     [(1, "Amel"), (2, "Skander"), (3, "Yosra")])
    conn.executemany("INSERT INTO grades VALUES (?, ?)", [(1, 15.0), (2, 9.0)])
    conn.commit()
    conn.close()
    return path


class TestStudentProject(unittest.TestCase):

    def test_01_load_data_returns_rows(self):
        self.assertEqual(len(sp().load_data(make_db())), 3)

    def test_02_load_data_keeps_student_without_grade(self):
        names = [r[0] for r in sp().load_data(make_db())]
        self.assertIn("Yosra", names)

    def test_03_average_simple(self):
        self.assertEqual(sp().average_grade([("a", 10.0), ("b", 20.0)]), 15.0)

    def test_04_average_empty_returns_zero(self):
        self.assertEqual(sp().average_grade([]), 0)

    def test_05_average_ignores_none(self):
        self.assertEqual(sp().average_grade([("a", 10.0), ("b", None)]), 10.0)

    def test_06_classify_excellent(self):
        self.assertEqual(sp().classify(18), "excellent")

    def test_07_classify_pass(self):
        self.assertEqual(sp().classify(12), "pass")

    def test_08_classify_fail(self):
        self.assertEqual(sp().classify(5), "fail")

    def test_09_classify_boundary_16(self):
        self.assertEqual(sp().classify(16), "excellent")

    def test_10_classify_handles_none(self):
        self.assertEqual(sp().classify(None), "fail")


if __name__ == "__main__":
    unittest.main()