"""Dashboard TuniSkill-DID (Track 6) - mode démo + API réelle."""
import json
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

if mode == "API réelle":
    offers, err = api_get(backend, "/api/offers/")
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
    covered = {"python": 1, "sql": 1, "power_bi": 0}
    validated = {"python": 0, "sql": 1 if case["decision"] == "issue" else 0, "power_bi": 0}
    df = pd.DataFrame({
        "compétence": REQUIRED,
        "preuves relevées": [covered[s] for s in REQUIRED],
        "validée par le mentor": [validated[s] for s in REQUIRED],
    })
    fig = px.bar(df, x="compétence", y=["preuves relevées", "validée par le mentor"],
                 barmode="group", range_y=[0, 1.2])
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Power BI reste à démontrer. Seule SQL est validée dans la démo.")
with right:
    st.subheader("Offres de stage par gouvernorat (démo)")
    gov = pd.DataFrame({
        "gouvernorat": ["Tunis", "Sfax", "Gafsa", "Kasserine", "Sidi Bouzid", "Kairouan"],
        "lat": [36.81, 34.74, 34.43, 35.17, 35.04, 35.68],
        "lon": [10.18, 10.76, 8.78, 8.83, 9.49, 10.10],
        "offres": [14, 6, 3, 2, 2, 3],
    })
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
st.subheader("Taux d'échec : anomalies et prévision glissante")
st.caption("Série synthétique reproductible (graine 42), en attendant les sorties ML de M2.")
rng = np.random.default_rng(42)
days = pd.date_range("2026-10-01", periods=60)
rate = np.clip(0.12 + 0.03 * np.sin(np.arange(60) / 7) + rng.normal(0, 0.015, 60), 0, 1)
anomaly_idx = [18, 41, 52]
rate[anomaly_idx] += 0.18
series = pd.Series(rate, index=days)
forecast = series.rolling(7).mean().shift(1)  # n'utilise que le passé
fig = go.Figure()
fig.add_scatter(x=days, y=series, name="taux d'échec réel")
fig.add_scatter(x=days, y=forecast, name="prévision (moyenne glissante 7 j)")
fig.add_scatter(x=days[anomaly_idx], y=series.iloc[anomaly_idx], mode="markers",
                name="anomalies", marker=dict(size=11, color="red"))
st.plotly_chart(fig, use_container_width=True)
mae = float((series - forecast).abs().dropna().mean())
st.caption(f"Erreur absolue moyenne de la prévision : {mae:.3f}")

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


@st.fragment(run_every=2)
def live_feed():
    idx = st.session_state["live_idx"]
    for line in case["trace"][:idx]:
        st.text(line)
    if idx < len(case["trace"]):
        st.session_state["live_idx"] = idx + 1


live_feed()