(
    '\n'
    "Analyse statique AST d'un fichier Python d'étudiante.\n"
    'Renvoie les fonctions (avec complexité cyclomatique), les requêtes SQL\n'
    'détectées et les compétences pour lesquelles il y a des preuves.\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import ast
import json
import re
import sys
from pathlib import Path

SQL_START = re.compile(r"\bSELECT\b", re.IGNORECASE)
SQL_JOIN = re.compile(r"\b(LEFT|RIGHT|INNER|FULL)\s+JOIN\b", re.IGNORECASE)


def cyclomatic_complexity(func: ast.AST) -> int:
    """1 + nombre de points de décision dans la fonction."""
    complexity = 1
    for node in ast.walk(func):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp)):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            complexity += len(node.ifs)
    return complexity


def analyze_source(source: str) -> dict:
    tree = ast.parse(source)
    findings = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            findings.append({
                "kind": "function",
                "name": node.name,
                "line": node.lineno,
                "complexity": cyclomatic_complexity(node),
            })
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if SQL_START.search(node.value):
                join = SQL_JOIN.search(node.value)
                findings.append({
                    "kind": "sql_query",
                    "name": f"{join.group(1).upper()} JOIN" if join else "SELECT",
                    "line": node.lineno,
                    "complexity": 1,
                })

    findings.sort(key=lambda f: f["line"])
    has_function = any(f["kind"] == "function" for f in findings)
    has_sql = any(f["kind"] == "sql_query" for f in findings)

    skills = []
    if has_function:
        skills.append("python")
    if has_sql:
        skills.append("sql")

    return {"ast_findings": findings, "skills_with_evidence": skills}


def analyze_file(path: str) -> dict:
    return analyze_source(Path(path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "fixtures/demo_repo/student_project.py"
    print(json.dumps(analyze_file(target), indent=2, ensure_ascii=False))