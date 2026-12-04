import subprocess

PASSWORD = "admin123"


def run_report(name):
    subprocess.call("echo " + name, shell=True)


def compute(expr):
    return eval(expr)