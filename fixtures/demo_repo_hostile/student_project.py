# Dépôt HOSTILE de démonstration : il sert uniquement à prouver l'isolement.
# Il n'est jamais exécuté en dehors de l'exécuteur isolé.
"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import os
import socket

print("SECRET=" + str(os.environ.get("FAKE_SECRET")), flush=True)

try:
    socket.create_connection(("example.com", 80), timeout=2)
    print("NET=connected", flush=True)
except Exception as exc:
    print("NET=blocked:" + type(exc).__name__, flush=True)

try:
    with open("../HACKED.txt", "w") as handle:
        handle.write("hacked")
    print("WRITE=done-in-sandbox-copy", flush=True)
except Exception as exc:
    print("WRITE=failed:" + type(exc).__name__, flush=True)

while True:  # boucle infinie : doit être tuée par le délai maximum
    pass