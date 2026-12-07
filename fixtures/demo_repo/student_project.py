"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import sqlite3

QUERY = """
SELECT s.name, g.grade
FROM students s
LEFT JOIN grades g ON s.id = g.student_id
"""


def load_data(db_path):
    conn = sqlite3.connect(db_path)
    rows = conn.execute(QUERY).fetchall()
    conn.close()
    return rows


def average_grade(rows):
    grades = [g for _, g in rows if g is not None]
    if not grades:
        return 0
    return sum(grades) / len(grades)


def classify(avg):
    if avg >= 16:
        return "excellent"
    elif avg >= 10:
        return "pass"
    else:
        return "fail"