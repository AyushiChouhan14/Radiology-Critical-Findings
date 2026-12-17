"""Phase 2: Send alerts when task is created or escalated (webhook). Store delivery status on Communication."""
import logging
from typing import Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


def send_task_created_alert(task_id: str, report_id: str, recipient_id: str, message: str) -> str:
    """
    Notify about new task (e.g. webhook). Returns delivery_status: "sent" or "failed".
    """
    url = getattr(settings, "notification_webhook_url", None)
    if not url:
        return "pending"
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.post(
                url,
                json={
                    "event": "task.created",
                    "task_id": task_id,
                    "report_id": report_id,
                    "recipient_id": recipient_id,
                    "message": message,
                },
            )
            if r.is_success:
                return "sent"
            return "failed"
    except Exception as e:
        logger.warning("Notification webhook failed: %s", e)
        return "failed"


def send_task_escalated_alert(task_id: str, original_task_id: str, senior_id: str, message: str) -> str:
    """Notify about escalation to senior. Returns delivery_status."""
    url = getattr(settings, "notification_webhook_url", None)
    if not url:
        return "pending"
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.post(
                url,
                json={
                    "event": "task.escalated",
                    "task_id": task_id,
                    "original_task_id": original_task_id,
                    "recipient_id": senior_id,
                    "message": message,
                },
            )
            if r.is_success:
                return "sent"
            return "failed"
    except Exception as e:
        logger.warning("Notification webhook failed: %s", e)
        return "failed"
