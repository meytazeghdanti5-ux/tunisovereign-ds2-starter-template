(
    'Dashboard TuniSkill-DID (Track 6) - mode démo + API réelle.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import json
from collections import deque
from threading import Thread
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
from agent.llm import LLMClient
from agent.service import CaseNotFoundError, get_case
from agent.speech import ALLOWED_EXTENSIONS, MAX_AUDIO_BYTES, SpeechClient
from agent.student_request import handle_student_request


from contracts.vc_credentials import (
    credential_hash,
    demo_holder_did,
    demo_issuer_key,
    did_key_from_public,
    issue_credential,
    verify_signature,
)

st.set_page_config(page_title="TuniSkill-DID", layout="wide")

TRACES_PATH = Path(__file__).resolve().parent.parent / "agent" / "traces" / "demo_traces.json"
DEFAULT_BACKEND = os.getenv("BACKEND_URL", "http://backend:8000")
DEMO_USER = os.getenv("DASHBOARD_USER", "demo_student")
DEMO_PASS = os.getenv("DEMO_PASSWORD", "Demo-Tuniskill-2026")
SCENARIO = {
    "student": "STU-001", "submission": "SUB-001", "job": "JOB-BI-001",
    "assessment": "ASSESS-001", "review": "REV-001", "credential": "VC-001",
}
REQUIRED = ["python", "sql", "power_bi"]
DECISION_LABEL = {
    "issue": ("Attestation émise", "success"),
    "waiting_review": ("En attente du mentor", "warning"),
    "request_more_evidence": ("Preuves supplémentaires demandées", "error"),
}


# ---------- chargement des données ----------
@st.cache_data
def load_traces():
    if TRACES_PATH.exists():
        return json.loads(TRACES_PATH.read_text(encoding="utf-8"))
    return []


def api_get(base, path):
    """Connexion JWT puis GET. Renvoie (donnees, erreur)."""
    try:
        t = requests.post(f"{base}/api/token/",
                          json={"username": DEMO_USER, "password": DEMO_PASS}, timeout=3)
        t.raise_for_status()
        r = requests.get(f"{base}{path}",
                         headers={"Authorization": f"Bearer {t.json()['access']}"}, timeout=3)
        r.raise_for_status()
        return r.json(), None
    except Exception as exc:
        return None, str(exc)


# ---------- barre latérale ----------
st.sidebar.title("TuniSkill-DID")
mode = st.sidebar.radio("Source des données", ["Mode démo", "API réelle"])
backend = st.sidebar.text_input("URL du backend", DEFAULT_BACKEND)
traces = load_traces()
if not traces:
    st.sidebar.error("agent/traces/demo_traces.json introuvable.")
    st.stop()
labels = [t["case"] for t in traces]
case = traces[labels.index(st.sidebar.selectbox("Cas de démonstration", labels))]
tests_total = 10
tests_passed = 8 if case["thread_id"] == "demo-3" else 9

st.title("TuniSkill-DID : audit des compétences et attestations vérifiables")
st.caption("ISG Tunis - DS2 Track 6. Données fictives du scénario commun.")

reference = None
if mode == "API réelle":
    offers, err = api_get(backend, "/api/offers/")
    if DEMO_USER == "demo_university_admin":
        subs, err2 = [], None
    else:
        subs, err2 = api_get(backend, "/api/submissions/")
    if err or err2:
        st.warning(f"Backend injoignable, repli sur le mode démo : {err or err2}")
    else:
        st.success("Backend Django connecté.")
        st.subheader("Offres (API réelle)")
        st.dataframe(pd.DataFrame([{
            "référence": o["reference"], "titre": o["title"],
            "compétences": ", ".join(s["name"] for s in o["required_skills"])}
            for o in offers]), use_container_width=True)
        st.subheader("Soumissions (API réelle)")
        if subs:
            st.dataframe(pd.DataFrame([{
                "référence": s["reference"], "offre": s["offer"],
                "créée le": s["created_at"],
                "validations": ", ".join(r.get("skill", "?") for r in s["skill_reviews"]) or "aucune"}
                for s in subs]), use_container_width=True)
            if backend.rstrip("/") == DEFAULT_BACKEND.rstrip("/"):
                st.subheader("Question en darja")
                reference = st.selectbox(
                    "Soumission concernée",
                    [submission["reference"] for submission in subs],
                )
                audio = st.file_uploader(
                    "Charger une question audio (10 Mo maximum)",
                    type=sorted(ALLOWED_EXTENSIONS),
                )

                if st.button("Transcrire et répondre", disabled=audio is None):
                    if audio.size > MAX_AUDIO_BYTES:
                        st.error("Le fichier dépasse 10 Mo.")
                    else:
                        try:
                            student_case = get_case(reference)
                            if not student_case.get("gap_report"):
                                st.info("L’évaluation de ce dossier doit d’abord être terminée.")
                            else:
                                with st.spinner("Transcription en cours…"):
                                    result = handle_student_request(
                                        LLMClient(provider="none"),
                                        SpeechClient(provider="local"),
                                        student_case,
                                        audio=audio.getvalue(),
                                        filename=audio.name,
                                    )
                                if result["transcript"]:
                                    st.markdown("**Transcription**")
                                    st.text(result["transcript"])
                                else:
                                    st.warning("La transcription a échoué. Essaie un autre enregistrement.")
                                st.markdown("**Réponse en darja**")
                                st.text(result["answer"])
                        except CaseNotFoundError:
                            st.info("L’agent n’a pas encore de dossier pour cette soumission.")
                        except ValueError as error:
                            st.error(str(error))
        else:
            if DEMO_USER != "demo_university_admin":
                st.info("Aucune soumission pour ce compte.")

# ---------- 1. KPI ----------
label, level = DECISION_LABEL.get(case["decision"], (case["decision"], "info"))
c1, c2, c3, c4 = st.columns(4)
c1.metric("Étudiante / soumission", f'{SCENARIO["student"]} / {SCENARIO["submission"]}')
c2.metric("Offre", SCENARIO["job"])
c3.metric("Tests réussis", f"{tests_passed}/{tests_total}", f"{tests_passed * 10}% (seuil 85%)")
c4.metric("Attestation", case["credential_id"] or "aucune")
getattr(st, level)(f"Décision de l'agent : {label}")

# ---------- 2 & 3. Compétences et carte ----------
left, right = st.columns(2)
with left:
    st.subheader("Écarts de compétences")
    skills = []
    covered = set()
    approved = set()
    missing = []

    if mode == "Mode démo":
        skills = REQUIRED
        covered = {"python", "sql"}
        approved = {"sql"} if case["decision"] == "issue" else set()
        missing = ["power_bi"]
        st.caption("Scénario de démonstration.")
    elif reference is None:
        st.info("Sélectionne une soumission réelle pour afficher ses compétences.")
    else:
        selected_submission = next(s for s in subs if s["reference"] == reference)
        try:
            gap = get_case(reference).get("gap_report")
        except CaseNotFoundError:
            gap = None

        if not gap:
            st.info("Le rapport de compétences n’est pas encore disponible pour cette soumission.")
        else:
            covered = set(gap.get("covered") or [])
            missing = gap.get("missing") or []
            approved = {
                review["skill"]
                for review in selected_submission["skill_reviews"]
                if review["decision"] == "APPROVED"
            }
            skills = sorted(covered | set(missing) | approved)
            st.caption(f"Soumission {reference}")

    if skills:
        df = pd.DataFrame({
            "compétence": skills,
            "preuves relevées": [int(skill in covered) for skill in skills],
            "validée par le mentor": [int(skill in approved) for skill in skills],
        })
        fig = px.bar(
            df,
            x="compétence",
            y=["preuves relevées", "validée par le mentor"],
            barmode="group",
            range_y=[0, 1.2],
        )
        st.plotly_chart(fig, use_container_width=True)
        if missing:
            st.caption("Compétences à démontrer : " + ", ".join(missing))
with right:
    st.subheader(
        "Offres de stage par gouvernorat (API)"
        if mode == "API réelle"
        else "Offres de stage par gouvernorat (démo)"
    )
    gov = pd.DataFrame({
        "gouvernorat": ["Tunis", "Sfax", "Gafsa", "Kasserine", "Sidi Bouzid", "Kairouan"],
        "lat": [36.81, 34.74, 34.43, 35.17, 35.04, 35.68],
        "lon": [10.18, 10.76, 8.78, 8.83, 9.49, 10.10],
        "offres": [14, 6, 3, 2, 2, 3],
    })
    if mode == "API réelle":
        locations = [offer.get("governorate") for offer in (offers or [])]
        counts = pd.Series(locations, dtype="object").value_counts()
        gov["offres"] = gov["gouvernorat"].map(counts).fillna(0).astype(int)
        gov = gov[gov["offres"] > 0]

        unmapped = len(locations) - int(gov["offres"].sum())
        if not locations:
            st.info("Aucune offre disponible pour la carte.")
        elif unmapped:
            st.caption(f"{unmapped} offre(s) sans gouvernorat affichable sur la carte.")

    fig = px.scatter_map(gov, lat="lat", lon="lon", size="offres", size_max=30,
                         hover_name="gouvernorat", text="gouvernorat", height=420,
                         color_discrete_sequence=["#d62728"], opacity=0.85,
                         map_style="open-street-map")
    fig.update_traces(textposition="top right")
    fig.update_layout(
        map=dict(center=dict(lat=34.5, lon=9.5), zoom=5.6),
        margin=dict(l=0, r=0, t=0, b=0),
    )
    st.plotly_chart(fig, use_container_width=True)

# ---------- 4. Anomalies et prévision ----------
st.subheader("Taux d’échec, anomalies et prévision")

ml_path = Path(__file__).resolve().parents[1] / "fixtures" / "ml_outputs.json"
if ml_path.is_file():
    ml_output = json.loads(ml_path.read_text(encoding="utf-8"))
    points = pd.DataFrame(ml_output["points"])
    points["date"] = pd.to_datetime(points["date"])
    metrics = ml_output["metrics"]

    region = st.selectbox("Région", sorted(points["region"].unique()))
    regional_points = points.loc[points["region"] == region].sort_values("date")
    anomalies = regional_points.loc[regional_points["anomaly"]]

    st.caption("Résultats du modèle M2 sur des données de test synthétiques.")

    fig = go.Figure()
    fig.add_scatter(
        x=regional_points["date"], y=regional_points["value"],
        mode="lines", name="Taux d’échec observé",
    )
    fig.add_scatter(
        x=regional_points["date"], y=regional_points["forecast"],
        mode="lines", name="Prévision par médiane glissante",
    )
    fig.add_scatter(
        x=anomalies["date"], y=anomalies["value"],
        mode="markers", name="Anomalies détectées",
        marker=dict(size=9, color="red"),
    )
    fig.update_yaxes(title_text="Taux d’échec", tickformat=".0%")
    st.plotly_chart(fig, use_container_width=True)

    st.caption(
        f"Sur le jeu de test complet : F1 = {metrics['f1']:.3f} "
        f"et erreur absolue moyenne sur les points normaux = "
        f"{metrics['mae_normal']:.4f}."
    )
else:
    st.warning("Le fichier des résultats ML n’est pas disponible.")

# ---------- 5. Console darja et traces ----------
st.subheader("Traces de l'agent")
for line in case["trace"]:
    st.code(line, language=None)
darja = next((l for l in case["trace"] if l.startswith("explication darja")), None)
oral = next((l for l in case["trace"] if l.startswith("question d'oral")), None)
if oral:
    st.info(oral)
if darja:
    st.success(darja)

# ---------- 6. Vérification de la VC (réelle, M4) ----------
st.subheader("Vérification de l'attestation")
if case["credential_id"]:
    key = demo_issuer_key()
    issuer_did = did_key_from_public(key.public_key())
    request = {"submission_id": SCENARIO["submission"], "review_id": SCENARIO["review"],
               "skill": "sql", "holder_did": demo_holder_did(SCENARIO["student"]),
               "credential_id": case["credential_id"]}
    review = {"review_id": SCENARIO["review"], "submission_id": SCENARIO["submission"],
              "skill": "sql", "decision": "validated"}
    vc = issue_credential(request, review, key, issued_at="2026-12-01T10:00:00Z")
    anchored_hash = credential_hash(vc)  # en réel : lu depuis Anvil via M4

    tamper = st.checkbox("Falsifier la copie (remplacer sql par power_bi)")
    shown = json.loads(json.dumps(vc))
    if tamper:
        shown["credentialSubject"]["skill"] = "power_bi"
    valid, reason = verify_signature(shown, {issuer_did})
    hash_ok = credential_hash(shown) == anchored_hash
    st.json(shown)
    st.write("Empreinte recalculée :", credential_hash(shown)[:26] + "...")
    st.write("Empreinte ancrée :", anchored_hash[:26] + "...")
    if valid and hash_ok:
        st.success(f"Attestation valide : {reason}")
    else:
        st.error(f"Vérification échouée : {reason}")
    st.caption("Signature Ed25519 réelle (M4). Le reçu tx_hash viendra de l'ancrage sur Anvil.")
else:
    st.warning("Aucune attestation émise pour ce cas.")

# ---------- 7. Flux d'événements en direct ----------
st.subheader("Flux d'événements en direct")
if st.button("Rejouer le flux en direct"):
    st.session_state["live_idx"] = 0
st.session_state.setdefault("live_idx", len(case["trace"]))


def read_event_stream(base, updates):
    try:
        login = requests.post(
            f"{base}/api/token/",
            json={"username": DEMO_USER, "password": DEMO_PASS},
            timeout=3,
        )
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access']}"}
        with requests.get(
            f"{base}/api/events/stream/",
            headers=headers,
            stream=True,
            timeout=(3, 5),
        ) as response:
            if response.status_code == 403:
                updates.append((None, "Le flux SSE est reserve aux administrateurs."))
                return
            response.raise_for_status()
            for line in response.iter_lines(chunk_size=1):
                if line.startswith(b"data: "):
                    updates.append((json.loads(line[6:]), None))
    except (requests.RequestException, ValueError, KeyError):
        updates.append((None, "Connexion au flux SSE impossible."))


@st.fragment(run_every=2)
def live_feed():
    if mode == "API r\u00e9elle":
        base = backend.rstrip("/")
        if base != DEFAULT_BACKEND.rstrip("/"):
            st.info("Le flux SSE utilise l'URL du backend configure.")
            return

        updates = st.session_state.setdefault("sse_updates", deque(maxlen=1))
        worker = st.session_state.get("sse_worker")
        latest = updates[-1] if updates else None

        if latest and latest[1]:
            st.warning(latest[1])
            if st.button("Reconnecter le flux SSE"):
                updates.clear()
                st.rerun()
            return

        if worker is None or not worker.is_alive():
            worker = Thread(target=read_event_stream, args=(base, updates), daemon=True)
            st.session_state["sse_worker"] = worker
            worker.start()

        if latest:
            st.dataframe(latest[0], use_container_width=True)
        else:
            st.info("Connexion au flux SSE en cours...")
        return

    idx = st.session_state["live_idx"]
    for line in case["trace"][:idx]:
        st.text(line)
    if idx < len(case["trace"]):
        st.session_state["live_idx"] = idx + 1


live_feed()