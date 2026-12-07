(
    '\n'
    "Processus enfant : exécute les tests d'évaluation sur le code de l'étudiante.\n"
    'Lancé UNIQUEMENT par isolated_tests.py, dans un dossier temporaire.\n'
    'Écrit une ligne  RESULT:{json}  sur la sortie standard.\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import io
import json
import socket
import sys
import unittest


def block_network():
    """Garde-fou logiciel : toute création de socket échoue.
    Ce n'est pas une frontière de sécurité (la vraie barrière est le conteneur
    sans réseau), mais cela empêche les accès réseau involontaires."""
    def refuse(*args, **kwargs):
        raise PermissionError("réseau interdit pendant l'évaluation")

    class BlockedSocket:
        def __init__(self, *args, **kwargs):
            refuse()

    socket.socket = BlockedSocket
    socket.create_connection = refuse
    socket.getaddrinfo = refuse


def apply_limits(cpu_seconds):
    """Limites système (Linux/macOS uniquement ; ignorées sous Windows)."""
    try:
        import resource
    except ImportError:
        return "no-rlimit"
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1_000_000, 1_000_000))
    return "rlimit"


def main():
    workdir, cpu_seconds = sys.argv[1], int(sys.argv[2])
    limits = apply_limits(cpu_seconds)
    block_network()
    sys.path.insert(0, workdir + "/code")
    sys.path.insert(0, workdir + "/tests")

    suite = unittest.TestLoader().discover(workdir + "/tests", pattern="test_*.py")
    total = suite.countTestCases()
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    passed = result.testsRun - len(result.failures) - len(result.errors)
    print("RESULT:" + json.dumps({"total": total, "passed": passed, "limits": limits}),
          flush=True)


if __name__ == "__main__":
    main()