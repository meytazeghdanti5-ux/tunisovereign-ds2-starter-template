(
    'Dashboard TuniSkill-DID (Track 6) - mode démo + API réelle.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import time
import hashlib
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

st.set_page_config(page_title="TuniSkill-DID", page_icon="🎓", layout="wide")

from html import escape

def visual_theme():
    st.markdown("""<style>
    .stApp {background:#f1f5f9;color:#0f172a;}
    [data-testid="stHeader"] {background:#f1f5f9;}
    [data-testid="stSidebar"] {background:#0f172a;}
    [data-testid="stSidebar"] p,[data-testid="stSidebar"] label,[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3 {color:#e2e8f0!important;}
    [data-testid="stSidebar"] [role="radiogroup"] {gap:10px;}
    .block-container {padding-top:2.5rem;max-width:1250px;}
    h1,h2,h3 {letter-spacing:-.035em;color:#0f172a;}
    [data-testid="stMetric"] {background:white;border:1px solid #e2e8f0;border-radius:16px;padding:20px;box-shadow:0 4px 12px #0f172a08;}
    [data-testid="stMetricValue"] {color:#0f766e;font-weight:700;}
    [data-testid="stExpander"], [data-testid="stForm"], [data-testid="stVerticalBlockBorderWrapper"] {background:white;border-radius:14px;}
    .stButton button,.stFormSubmitButton button,.stDownloadButton button {border-radius:10px;font-weight:600;border:1px solid #0f766e;color:#0f766e;background:white;}
    .stButton button:hover,.stFormSubmitButton button:hover {background:#0f766e;color:white;}
    .ts-hero {background:linear-gradient(115deg,#0f172a,#115e59);color:white;border-radius:18px;padding:28px 32px;margin:8px 0 24px;}
    .ts-hero h1 {color:white;margin:6px 0;font-size:2rem;}
    .ts-hero p {color:#ccfbf1;margin:0;}
    .ts-kicker {font-size:.75rem;letter-spacing:.15em;font-weight:700;color:#99f6e4;}
    .ts-brand {font-size:1.55rem;font-weight:800;color:white;letter-spacing:-.05em;}
    .ts-brand span {color:#5eead4;}
    .ts-brand small {display:block;font-size:.65rem;letter-spacing:.13em;color:#94a3b8;}
    [data-testid="stAppDeployButton"], .stAppDeployButton {display:none!important;}
    [data-testid="stSidebar"] .stButton button {background:#134e4a!important;border:1px solid #5eead4!important;color:white!important;width:100%;}
    [data-testid="stSidebar"] .stButton button p {color:white!important;}
    [data-testid="stSidebar"] .stButton button:hover {background:#0f766e!important;}
    [data-testid="stRadio"] input:checked + div {background-color:#0f766e!important;border-color:#0f766e!important;}
    [data-testid="stRadio"] [role="radio"][aria-checked="true"] {border-color:#0f766e!important;}
    [data-testid="stRadio"] label:has(input:checked) > div:first-child {background-color:#0f766e!important;border-color:#0f766e!important;}
    [data-testid="stProgress"] [role="progressbar"] > div {background-color:#0f766e!important;}
    .stDownloadButton button:hover {background:#0f766e;color:white;}
    </style>""",unsafe_allow_html=True)

def hero(title, subtitle, kicker="TUNISKILL / DIGITAL IDENTITY"):
    st.markdown(f'<div class="ts-hero"><div class="ts-kicker">{escape(kicker)}</div><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>',unsafe_allow_html=True)

visual_theme()
st.sidebar.markdown('<div class="ts-brand">Tuni<span>Skill</span> · DID<small>PASSEPORT DE COMPÉTENCES</small></div>',unsafe_allow_html=True)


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


# ---------- espace étudiant authentifié ----------
def registration_errors(payload):
    """Présente les erreurs de validation sans afficher le JSON brut."""
    messages = []
    if not isinstance(payload, dict):
        return ["Vérifie les informations saisies."]
    for field, errors in payload.items():
        for error in errors if isinstance(errors, list) else [errors]:
            msg = str(error).lower()
            if "too short" in msg or "at least 8" in msg:
                label = "Le mot de passe doit contenir au moins 8 caractères."
            elif "entirely numeric" in msg:
                label = "Le mot de passe ne doit pas contenir uniquement des chiffres."
            elif "too common" in msg:
                label = "Choisis un mot de passe moins courant."
            elif "too similar" in msg:
                label = "Le mot de passe doit être différent du nom d'utilisateur."
            elif field == "username" and ("already" in msg or "unique" in msg or "exists" in msg):
                label = "Ce nom d'utilisateur est déjà utilisé."
            elif field == "username":
                label = "Vérifie le nom d'utilisateur choisi."
            elif field == "password":
                label = "Choisis un mot de passe plus sécurisé."
            else:
                label = "Vérifie les informations saisies."
            if label not in messages:
                messages.append(label)
    return messages or ["Vérifie les informations saisies."]


def student_portal():
    base = DEFAULT_BACKEND.rstrip("/")
    auth = st.session_state.get("student_auth")
    if not auth:
        hero("Ton avenir commence ici", "Valorise tes compétences et construis ton passeport numérique.", "BIENVENUE SUR TUNISKILL")
        login_tab, register_tab = st.tabs(["Connexion", "Inscription"])
        with login_tab:
            with st.form("student_login", clear_on_submit=True):
                username = st.text_input("Nom d'utilisateur")
                password = st.text_input("Mot de passe", type="password")
                login = st.form_submit_button("Se connecter")
            if login:
                try:
                    r = requests.post(base + "/api/token/", json={"username": username.strip(), "password": password}, timeout=10)
                    r.raise_for_status()
                    token = r.json()["access"]
                    check = requests.get(base + "/api/auth/me/", headers={"Authorization": "Bearer " + token}, timeout=10)
                    check.raise_for_status()
                    profile = check.json()
                    st.session_state.clear()
                    st.session_state["student_auth"] = {"username": profile["username"], "token": token, "role": profile["role"]}
                    st.rerun()
                except (requests.RequestException, KeyError, ValueError):
                    st.error("Connexion impossible. Vérifie tes identifiants et le serveur.")
        with register_tab:
            with st.form("student_register", clear_on_submit=True):
                new_user = st.text_input("Choisir un nom d'utilisateur")
                new_pass = st.text_input("Choisir un mot de passe", type="password")
                confirm = st.text_input("Confirmer le mot de passe", type="password")
                register = st.form_submit_button("Créer mon compte")
            if register:
                if not new_user.strip() or not new_pass or new_pass != confirm:
                    st.error("Vérifie les champs et la confirmation du mot de passe.")
                else:
                    try:
                        r = requests.post(base + "/api/auth/register/", json={"username": new_user.strip(), "password": new_pass}, timeout=10)
                        if r.status_code == 201:
                            st.success("Compte créé. Connecte-toi dans l'onglet Connexion.")
                        else:
                            st.error("Inscription refusée.")
                            if r.status_code == 400:
                                for message in registration_errors(r.json()):
                                    st.warning(message)
                    except (requests.RequestException, ValueError):
                        st.error("Serveur indisponible.")
        return
    st.sidebar.caption("Connecté : " + auth["username"])
    st.sidebar.caption({"STUDENT":"Étudiant","MENTOR":"Mentor","RECRUITER":"Recruteur","UNIVERSITY_ADMIN":"Administrateur"}.get(auth.get("role"),""))
    if st.sidebar.button("Se déconnecter"):
        st.session_state.clear()
        st.rerun()
    role = auth.get("role")
    if role != "STUDENT":
        staff_portal(base, auth)
        return
    hero("Bienvenue, " + auth["username"], "Retrouve tes projets, tes compétences et tes attestations.", "ESPACE ÉTUDIANT")
    headers = {"Authorization": "Bearer " + auth["token"]}
    try:
        responses = [requests.get(base + path, headers=headers, timeout=10) for path in ("/api/offers/", "/api/submissions/")]
        if any(r.status_code == 401 for r in responses):
            st.session_state.clear()
            st.rerun()
        for r in responses:
            r.raise_for_status()
        offers, subs = [r.json() for r in responses]
        offers = offers.get("results", []) if isinstance(offers, dict) else offers
        subs = subs.get("results", []) if isinstance(subs, dict) else subs
    except (requests.RequestException, ValueError):
        st.error("Impossible de charger tes données.")
        return
    page = st.sidebar.radio("Navigation", ["Vue d’ensemble", "Offres et soumission", "Mes projets et compétences", "Mes attestations", "Partage et confidentialité", "Assistant IA"], key="student_nav")
    if page == "Vue d’ensemble":
        evaluated = [x["assessment"] for x in subs if x.get("assessment")]
        scores = [100*a["tests_passed"]/a["tests_total"] for a in evaluated if a.get("tests_total")]
        approved = {r["skill"] for x in subs for r in (x.get("skill_reviews") or []) if r.get("decision") == "APPROVED"}
        c1,c2,c3 = st.columns(3)
        c1.metric("Projets soumis", len(subs))
        c2.metric("Meilleur score", f"{max(scores):.0f}%" if scores else "—")
        c3.metric("Compétences validées", len(approved))
        st.subheader("Ton parcours")
        if subs:
            selected_ref = st.selectbox("Suivre un dossier", [x["reference"] for x in subs], key="overview_ref")
            selected = next(x for x in subs if x["reference"] == selected_ref)
            reviewed = any(r.get("decision") == "APPROVED" for r in (selected.get("skill_reviews") or []))
            evaluated_ok = bool(selected.get("assessment"))
            issued = False
            credential_known = True
            try:
                response = requests.get(base + f"/api/submissions/{selected_ref}/credential/", headers=headers, timeout=10)
                issued = response.status_code == 200
                credential_known = response.status_code in (200, 404)
            except requests.RequestException:
                credential_known = False
            stages = [True, evaluated_ok, reviewed, issued]
            labels = ["Projet soumis", "Évaluation disponible", "Compétence validée", "Attestation émise"]
            count = sum(stages)
            st.progress(count / 4, text=f"{count}/4 jalons atteints pour ce dossier")
            for col, label, done in zip(st.columns(4), labels, stages):
                col.caption(("✓ " if done else "○ ") + label)
            if not credential_known:
                st.caption("Statut de l’attestation temporairement indisponible.")
        else:
            st.progress(0, text="0/4 jalons atteints")
            st.caption("Projet soumis → Évaluation → Validation mentor → Attestation")
        if subs:
            st.dataframe(pd.DataFrame([{"Projet":x["repository_url"],"Offre":x["offer"],"Évaluation":(x.get("assessment") or {}).get("status","En attente")} for x in subs]),hide_index=True,width="stretch")
        else:
            st.info("Commence par choisir une offre dans le menu.")
        return
    if page == 'Offres et soumission':
        st.subheader("Offres de stage")
        if offers:
            st.dataframe(pd.DataFrame([{"Offre": o["reference"], "Titre": o["title"], "Compétences": ", ".join(x["name"] for x in o["required_skills"])} for o in offers]), width="stretch")
            with st.form("new_submission", clear_on_submit=True):
                offer = st.selectbox("Offre", [o["reference"] for o in offers])
                repo = st.text_input("URL du projet GitHub")
                submit = st.form_submit_button("Soumettre mon projet")
            if submit:
                from urllib.parse import urlsplit
                parsed = urlsplit(repo.strip())
                if parsed.scheme != "https" or parsed.netloc.lower() != "github.com" or len(parsed.path.strip("/").split("/")) != 2:
                    st.error("Saisis une URL HTTPS de dépôt GitHub.")
                else:
                    try:
                        with st.spinner("Enregistrement et évaluation du projet…"):
                            r = requests.post(base + "/api/submissions/", headers=headers, json={"offer": offer, "repository_url": repo.strip()}, timeout=120)
                        if r.status_code == 201:
                            st.session_state["submission_notice"] = r.json()["reference"]
                            st.rerun()
                        else:
                            st.error(f"Soumission refusée (HTTP {r.status_code}).")
                    except (requests.RequestException, ValueError, KeyError):
                        st.warning("Résultat incertain. Actualise la liste avant de soumettre à nouveau.")
        if st.session_state.get("submission_notice"):
            st.success("Soumission enregistrée : " + st.session_state.pop("submission_notice"))

        return
    if page == 'Mes projets et compétences':
        if not subs:
            st.info("Soumets d’abord un projet depuis le menu Offres et soumission.")
            return
        st.subheader("Mes soumissions")
        st.button("Actualiser mes résultats")
        if not subs:
            st.info("Tu n'as pas encore de soumission.")
            return
        for sub in subs:
            with st.expander(sub["reference"] + " — " + sub["offer"]):
                st.write(sub["repository_url"])
                assessment = sub.get("assessment")
                if assessment:
                    st.write("Statut :", assessment["status"])
                    st.metric("Tests réussis", f"{assessment['tests_passed']}/{assessment['tests_total']}")
                else:
                    st.info("Évaluation non disponible.")
                try:
                    gap = get_case(sub["reference"]).get("gap_report")
                except CaseNotFoundError:
                    gap = None
                if gap:
                    st.write("Preuves relevées :", ", ".join(gap.get("covered") or []) or "Aucune")
                    st.write("Compétences à démontrer :", ", ".join(gap.get("missing") or []) or "Aucune")
                reviews = sub.get("skill_reviews") or []
                if reviews:
                    st.dataframe(pd.DataFrame(reviews), width="stretch", hide_index=True)
                else:
                    st.caption("Aucune décision du mentor pour le moment.")

        return
    if page == 'Mes attestations':
        if not subs:
            st.info("Soumets d’abord un projet depuis le menu Offres et soumission.")
            return
        st.subheader("Mes attestations numériques")
        for sub in subs:
            with st.container(border=True):
                # ---------- Attestation numérique réelle ----------
                st.markdown("#### Mon attestation numérique")

                ref = sub["reference"]
                credential_path = f"/api/submissions/{ref}/credential/"

                try:
                    response = requests.get(
                        base + credential_path,
                        headers=headers,
                        timeout=10,
                    )

                    if response.status_code == 404:
                        st.info("Aucune attestation disponible pour le moment.")

                    elif response.status_code == 401:
                        st.session_state.clear()
                        st.rerun()

                    elif response.status_code == 200:
                        cert = response.json()

                        st.success("Attestation numérique émise")

                        st.write("Identifiant :", cert["credential_id"])

                        subject = cert["vc"].get("credentialSubject", {})
                        st.write("Compétence certifiée :", subject.get("skill", "Non renseignée"))

                        col1, col2 = st.columns(2)

                        col1.metric("Chain ID", cert["chain_id"])
                        col2.metric("Bloc blockchain", cert["block_number"])

                        with st.expander("Preuves techniques blockchain"):
                            st.caption("Empreinte SHA-256")
                            st.code(cert["credential_hash"], language=None)

                            st.caption("Hash de transaction")
                            st.code(cert["tx_hash"], language=None)

                            st.caption("Adresse du smart contract")
                            st.code(cert["contract_address"], language=None)

                        st.download_button(
                            "Télécharger mon attestation JSON",
                            data=json.dumps(
                                cert["vc"],
                                indent=2,
                                ensure_ascii=False,
                            ),
                            file_name=f"{cert['credential_id']}.json",
                            mime="application/json",
                            key=f"download_vc_{ref}",
                        )

                        if st.button(
                            "Vérifier mon attestation",
                            key=f"verify_vc_{ref}",
                        ):
                            with st.spinner("Vérification sur la blockchain..."):
                                verification = requests.get(
                                    base + credential_path + "verify/",
                                    headers=headers,
                                    timeout=30,
                                )
                                verification.raise_for_status()
                                result = verification.json()

                            if result.get("valid"):
                                st.success(
                                    "Attestation valide : signature numérique "
                                    "et empreinte blockchain vérifiées."
                                )
                                st.write("Bloc vérifié :", result.get("block_number"))
                            else:
                                st.error(
                                    result.get("reason", "Attestation non valide.")
                                )

                    else:
                        st.warning(
                            f"Attestation inaccessible (HTTP {response.status_code})."
                        )

                except (requests.RequestException, ValueError, KeyError):
                    st.error("Impossible de consulter ou vérifier l'attestation.")

        return
    if page == 'Partage et confidentialité':
        if not subs:
            st.info("Soumets d’abord un projet depuis le menu Offres et soumission.")
            return
        # ---------- Consentement étudiant ----------
        st.subheader("Partage de mes dossiers")

        try:
            response = requests.get(
                base + "/api/student/recruiters/",
                headers=headers,
                timeout=10,
            )
            response.raise_for_status()

            recruiters = [
                item["username"] for item in response.json()
            ]

            consent_ref = st.selectbox(
                "Dossier à partager",
                [s["reference"] for s in subs],
                key="consent_submission",
            )

            consent_path = (
                f"/api/submissions/{consent_ref}/consent/"
            )

            response = requests.get(
                base + consent_path,
                headers=headers,
                timeout=10,
            )
            response.raise_for_status()

            authorized = response.json()["authorized_recruiters"]

            st.caption(
                "Tu contrôles les recruteurs autorisés "
                "à consulter ton dossier."
            )

            with st.form(f"consent_form_{consent_ref}"):
                selected = st.multiselect(
                    "Recruteurs autorisés",
                    recruiters,
                    default=[
                        name for name in authorized
                        if name in recruiters
                    ],
                )

                save_consent = st.form_submit_button(
                    "Enregistrer mon consentement"
                )

            if save_consent:
                response = requests.patch(
                    base + consent_path,
                    headers=headers,
                    json={"authorized_recruiters": selected},
                    timeout=10,
                )
                response.raise_for_status()
                st.success("Consentement mis à jour.")
                st.rerun()

            if authorized:
                st.success(
                    "Dossier partagé avec : "
                    + ", ".join(authorized)
                )

                if st.button(
                    "Retirer toutes les autorisations",
                    key=f"revoke_{consent_ref}",
                ):
                    response = requests.patch(
                        base + consent_path,
                        headers=headers,
                        json={"authorized_recruiters": []},
                        timeout=10,
                    )
                    response.raise_for_status()
                    st.rerun()

            else:
                st.info("Ton dossier est privé.")

        except (requests.RequestException, ValueError, KeyError):
            st.error("Impossible de gérer le consentement.")


        return
    if page == 'Assistant IA':
        if not subs:
            st.info("Soumets d’abord un projet depuis le menu Offres et soumission.")
            return
        st.divider()
        st.caption("Assistant cloud : utiliser uniquement des dossiers et questions fictifs pour cette démonstration.")
        if not st.checkbox("Je confirme utiliser uniquement des données fictives pour l'assistant IA"):
            return
        st.header("🎙️ TuniSkill Assistant")
        st.caption("Ton assistant en darja tunisienne")
        reference = st.selectbox("Sélectionne ton projet", [s["reference"] for s in subs])
        history_key = f"chat_history_{reference}"
        processed_key = f"processed_audio_{reference}"
        st.session_state.setdefault(history_key, [])
        with st.chat_message("assistant"):
            st.write("Aslema ! Es2elni 3la les compétences mte3ek.")
        for message in st.session_state[history_key]:
            with st.chat_message(message["role"]):
                st.write(message["content"])
                if message.get("details"):
                    st.caption(message["details"])
        input_mode = st.radio("Mode de question", ["🎙️ Vocal", "⌨️ Texte"], horizontal=True)
        audio = None
        question = None
        send = False
        if input_mode == "🎙️ Vocal":
            audio = st.audio_input("Appuie pour parler, puis arrête l'enregistrement", key=f"micro_{reference}")
            if audio is not None:
                audio_hash = hashlib.sha256(audio.getvalue()).hexdigest()
                send = st.session_state.get(processed_key) != audio_hash
        else:
            with st.form(f"question_{reference}", clear_on_submit=True):
                question = st.text_input("Ta question en darja")
                send = st.form_submit_button("Envoyer")
        if send and (audio is not None or (question and question.strip())):
            if audio is not None:
                st.session_state[processed_key] = audio_hash
            try:
                student_case = get_case(reference)
                if not student_case.get("gap_report"):
                    st.info("L'évaluation doit d'abord être terminée.")
                elif audio is not None and audio.size > MAX_AUDIO_BYTES:
                    st.error("Le fichier dépasse 10 Mo.")
                else:
                    start = time.perf_counter()
                    llm = LLMClient(timeout=120.0)
                    speech = SpeechClient(provider="local")
                    with st.spinner("L'assistant prépare ta réponse…"):
                        if audio is not None:
                            result = handle_student_request(llm, speech, student_case, audio=audio.getvalue(), filename="question.wav")
                        else:
                            result = handle_student_request(llm, speech, student_case, text=question.strip())
                    elapsed = time.perf_counter() - start
                    transcript = result.get("transcript") or (question if audio is None else "")
                    if not transcript:
                        st.warning("Transcription échouée. Enregistre une nouvelle question.")
                    else:
                        source = result.get("source", "inconnue")
                        model = result.get("model", llm.provider)
                        label = f"LLM — {model}" if source == "llm" else f"Source : {source} — {model}"
                        st.session_state[history_key].extend([
                            {"role": "user", "content": transcript},
                            {"role": "assistant", "content": result["answer"], "details": f"{label} | {elapsed:.2f} secondes"},
                        ])
                        st.rerun()
            except CaseNotFoundError:
                st.info("Aucune évaluation disponible pour ce projet.")
            except Exception as error:
                st.error(f"Erreur : {error}")
        if st.button("Effacer la conversation", key=f"clear_{reference}"):
            st.session_state[history_key] = []
            st.rerun()
        st.divider()

        return

def staff_portal(base, auth):
    headers = {"Authorization": "Bearer " + auth["token"]}
    def call(method, path, **kwargs):
        r = requests.request(method, base + path, headers=headers, timeout=120, **kwargs)
        if r.status_code == 401:
            st.session_state.clear()
            st.rerun()
        r.raise_for_status()
        return r.json()
    role = auth.get("role")
    try:
        if role == "UNIVERSITY_ADMIN":
            hero("Pilotage universitaire", "Supervise les dossiers et les affectations.", "ADMINISTRATION")
            subs = call("GET", "/api/admin/submissions/")
            users = call("GET", "/api/admin/stakeholders/")
            c1,c2,c3 = st.columns(3)
            c1.metric("Dossiers",len(subs))
            c2.metric("Mentors actifs",sum(u["role"]=="MENTOR" for u in users))
            c3.metric("À attribuer",sum(not x.get("mentor") for x in subs))
            st.dataframe(pd.DataFrame([{"Dossier": x["reference"], "Étudiant": x["student"], "Mentor": x.get("mentor") or "Non attribué"} for x in subs]), width="stretch")
            if not subs:
                return
            ref = st.selectbox("Dossier à attribuer", [x["reference"] for x in subs])
            sub = next(x for x in subs if x["reference"] == ref)
            mentors = [None] + [u["username"] for u in users if u["role"] == "MENTOR"]
            with st.form("assign_" + ref):
                mentor = st.selectbox("Mentor", mentors, index=mentors.index(sub.get("mentor")) if sub.get("mentor") in mentors else 0, format_func=lambda x: x or "Non attribué")
                save = st.form_submit_button("Enregistrer l'attribution")
            if save:
                call("PATCH", f"/api/submissions/{ref}/access/", json={"mentor": mentor})
                st.session_state["staff_notice"] = "Attribution enregistrée."
                st.rerun()
            st.subheader("Événements récents")
            st.dataframe(pd.DataFrame(call("GET", "/api/events/")), width="stretch")
        elif role == "MENTOR":
            hero("Validation des compétences", "Analyse les preuves et accompagne les étudiants.", "ESPACE MENTOR")
            subs = call("GET", "/api/mentor/submissions/")
            offers = call("GET", "/api/offers/")
            if isinstance(offers, dict):
                offers = offers.get("results", [])
            if not subs:
                st.info("Aucun dossier attribué.")
                return
            c1,c2 = st.columns(2)
            c1.metric("Dossiers attribués",len(subs))
            c2.metric("Décisions enregistrées",sum(len(x.get("skill_reviews") or []) for x in subs))
            ref = st.selectbox("Dossier attribué", [x["reference"] for x in subs])
            sub = next(x for x in subs if x["reference"] == ref)
            st.write("Étudiant :", sub["student"])
            st.write("Projet :", sub["repository_url"])
            assessment = sub.get("assessment")
            if assessment:
                st.metric("Tests réussis", f"{assessment['tests_passed']}/{assessment['tests_total']}")
            try:
                gap = get_case(ref).get("gap_report") or {}
            except CaseNotFoundError:
                gap = {}
            st.write("Preuves relevées :", gap.get("covered", []))
            st.write("Compétences à démontrer :", gap.get("missing", []))
            reviews = sub.get("skill_reviews", [])
            st.write("Décisions enregistrées :", reviews)
            offer = next((o for o in offers if o["reference"] == sub["offer"]), {})
            remaining = [x["code"] for x in offer.get("required_skills", []) if x["code"] not in {r["skill"] for r in reviews}]
            if assessment and gap and remaining:
                with st.form("review_" + ref):
                    skill = st.selectbox("Compétence", remaining, index=remaining.index("sql") if "sql" in remaining else 0)
                    decision = st.radio("Décision", ["APPROVED", "REJECTED"], index=None, format_func=lambda x: "Valider" if x == "APPROVED" else "Refuser")
                    comment = st.text_area("Commentaire")
                    save = st.form_submit_button("Enregistrer la décision")
                if save:
                    if decision is None:
                        st.warning("Choisis une décision.")
                    else:
                        call("POST", f"/api/submissions/{ref}/reviews/", json={"skill": skill, "decision": decision, "comment": comment})
                        st.session_state["staff_notice"] = "Décision enregistrée. L’émission de l’attestation reste à vérifier."
                        st.rerun()
        elif role == "RECRUITER":
            hero("Talents et compétences", "Découvre les dossiers partagés et leurs preuves vérifiables.", "ESPACE RECRUTEUR")

            st.caption(
                "Seuls les dossiers partagés avec ton compte "
                "sont accessibles."
            )

            st.button("Actualiser les dossiers")
            query = """
            query {
                sharedSubmissions {
                    reference
                    validatedSkills {
                        code
                        name
                    }
                    credential {
                        credentialId
                        credentialHash
                        txHash
                        chainId
                        blockNumber
                        valid
                        verificationReason
                    }
                }
            }
            """

            response = requests.post(
                base + "/graphql/",
                headers=headers,
                json={"query": query},
                timeout=15,
            )
            response.raise_for_status()

            result = response.json()

            if result.get("errors"):
                st.error("Consultation GraphQL refusée.")
                return

            dossiers = result.get("data", {}).get(
                "sharedSubmissions", []
            )

            c1, c2 = st.columns(2)

            c1.metric("Dossiers partagés", len(dossiers))

            c2.metric(
                "Compétences validées",
                sum(
                    len(d["validatedSkills"])
                    for d in dossiers
                ),
            )

            if not dossiers:
                st.info(
                    "Aucun étudiant ne partage "
                    "actuellement son dossier avec toi."
                )

            for dossier in dossiers:
                with st.container(border=True):
                    st.subheader(dossier["reference"])

                    st.caption(
                        "Accès autorisé par consentement étudiant"
                    )

                    skills = dossier["validatedSkills"]

                    if skills:
                        for skill in skills:
                            st.success(
                                "Compétence validée : "
                                + skill["name"]
                            )
                    else:
                        st.info(
                            "Aucune compétence validée."
                        )
                    cert = dossier.get("credential")

                    st.markdown("#### Attestation numérique")

                    if cert:
                        if cert["valid"]:
                            st.success(
                                "Attestation authentique et vérifiée"
                            )
                        else:
                            st.warning(
                                cert["verificationReason"]
                            )

                        st.write(
                            "Identifiant :",
                            cert["credentialId"],
                        )

                        c1, c2 = st.columns(2)

                        c1.metric(
                            "Chain ID", cert["chainId"]
                        )

                        c2.metric(
                            "Bloc blockchain", cert["blockNumber"]
                        )

                        with st.expander("Preuves blockchain"):
                            st.caption("Empreinte SHA-256")
                            st.code(cert["credentialHash"])

                            st.caption("Transaction blockchain")
                            st.code(cert["txHash"])

                    else:
                        st.info("Aucune attestation disponible.")
            st.caption(
                "Source : API GraphQL Django — données réelles."
            )
        else:
            st.error("Rôle non reconnu. Déconnecte-toi puis reconnecte-toi.")
        if st.session_state.get("staff_notice"):
            st.success(st.session_state.pop("staff_notice"))
    except requests.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "indisponible"
        st.error(f"Requête impossible : {status}. Actualise avant de réessayer une modification.")


# Le tableau historique reste accessible pour la démonstration locale.
if DEMO_USER != "demo_university_admin":
    portal = st.sidebar.radio("Espace", ["Espace connecté", "Tableau de démonstration"])
    if portal == "Espace connecté":
        student_portal()
        st.stop()

# ---------- barre latérale ----------
st.sidebar.title("TuniSkill-DID")
mode = st.sidebar.radio("Source des données", ["Mode démo", "API réelle"])
backend = DEFAULT_BACKEND
traces = load_traces()
if not traces:
    st.sidebar.error("agent/traces/demo_traces.json introuvable.")
    st.stop()
labels = [t["case"] for t in traces]
case = traces[labels.index(st.sidebar.selectbox("Cas de démonstration", labels))]
tests_total = 10
tests_passed = 8 if case["thread_id"] == "demo-3" else 9

hero("Observatoire des compétences", "Audit, anomalies, cartographie et attestations.", "TABLEAU DE DÉMONSTRATION")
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
                st.caption("Assistant cloud : données fictives uniquement.")
                demo_cloud = st.checkbox("Autoriser l’assistant cloud pour des données fictives", key="demo_cloud_consent")
                st.header("🎙️ TuniSkill Assistant")
                st.caption("Ton assistant en darja tunisienne")
                reference = st.selectbox("Sélectionne ton projet", [s["reference"] for s in subs])
                history_key = f"chat_history_{reference}"
                processed_key = f"processed_audio_{reference}"
                st.session_state.setdefault(history_key, [])
                with st.chat_message("assistant"):
                    st.write("Aslema ! Es2elni 3la les compétences mte3ek.")
                for message in st.session_state[history_key]:
                    with st.chat_message(message["role"]):
                        st.write(message["content"])
                        if message.get("details"):
                            st.caption(message["details"])
                input_mode = st.radio("Mode de question", ["🎙️ Vocal", "⌨️ Texte"], horizontal=True)
                audio = None
                question = None
                send = False
                if input_mode == "🎙️ Vocal":
                    audio = st.audio_input("Appuie pour parler, puis arrête l'enregistrement", key=f"micro_{reference}")
                    if audio is not None:
                        audio_hash = hashlib.sha256(audio.getvalue()).hexdigest()
                        send = st.session_state.get(processed_key) != audio_hash
                else:
                    with st.form(f"question_{reference}", clear_on_submit=True):
                        question = st.text_input("Ta question en darja")
                        send = st.form_submit_button("Envoyer")
                if send and (audio is not None or (question and question.strip())):
                    if audio is not None:
                        st.session_state[processed_key] = audio_hash
                    try:
                        student_case = get_case(reference)
                        if not student_case.get("gap_report"):
                            st.info("L'évaluation doit d'abord être terminée.")
                        elif audio is not None and audio.size > MAX_AUDIO_BYTES:
                            st.error("Le fichier dépasse 10 Mo.")
                        else:
                            start = time.perf_counter()
                            llm = LLMClient(provider=None if demo_cloud else "none", timeout=120.0)
                            speech = SpeechClient(provider="local")
                            with st.spinner("L'assistant prépare ta réponse…"):
                                if audio is not None:
                                    result = handle_student_request(llm, speech, student_case, audio=audio.getvalue(), filename="question.wav")
                                else:
                                    result = handle_student_request(llm, speech, student_case, text=question.strip())
                            elapsed = time.perf_counter() - start
                            transcript = result.get("transcript") or (question if audio is None else "")
                            if not transcript:
                                st.warning("Transcription échouée. Enregistre une nouvelle question.")
                            else:
                                source = result.get("source", "inconnue")
                                model = result.get("model", llm.provider)
                                label = f"LLM — {model}" if source == "llm" else f"Source : {source} — {model}"
                                st.session_state[history_key].extend([
                                    {"role": "user", "content": transcript},
                                    {"role": "assistant", "content": result["answer"], "details": f"{label} | {elapsed:.2f} secondes"},
                                ])
                                st.rerun()
                    except CaseNotFoundError:
                        st.info("Aucune évaluation disponible pour ce projet.")
                    except Exception as error:
                        st.error(f"Erreur : {error}")
                if st.button("Effacer la conversation", key=f"clear_{reference}"):
                    st.session_state[history_key] = []
                    st.rerun()
                st.divider()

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
            color_discrete_sequence=["#0f766e", "#334155"],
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
                         color_discrete_sequence=["#0f766e"], opacity=0.85,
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
        mode="lines", name="Taux d’échec observé", line=dict(color="#0f766e"),
    )
    fig.add_scatter(
        x=regional_points["date"], y=regional_points["forecast"],
        mode="lines", name="Prévision par médiane glissante", line=dict(color="#64748b", dash="dash"),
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
    st.write("Empreinte de référence (simulation) :", anchored_hash[:26] + "...")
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