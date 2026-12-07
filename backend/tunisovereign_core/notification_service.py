"""Service de notifications automatiques TuniSkill-DID."""

import os
import logging
import requests

logger = logging.getLogger(__name__)


def send_skill_alert(submission_id, event_type, state):

    webhook_url = os.getenv(
        "N8N_ALERT_WEBHOOK_URL",
        "http://n8n-boundary:5678/webhook/alerte-skill",
    )

    payload = {
        "type": event_type,
        "submission_id": submission_id,
        "state": state,
    }

    try:
        response = requests.post(
            webhook_url,
            json=payload,
            timeout=10,
        )

        response.raise_for_status()

        logger.info(
            "Notification n8n envoyee : %s",
            submission_id,
        )

        return True

    except requests.RequestException as exc:

        logger.warning(
            "Notification n8n echouee pour %s : %s",
            submission_id,
            exc,
        )

        return False