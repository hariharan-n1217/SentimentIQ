"""
Alert service.
Triggers asynchronous notifications when negative feedback exceeds threshold.
"""
from app.utils.email_alerts import check_and_trigger_manager_alert


def check_and_alert(product_id: int):
    """Check product sentiment and dispatch alert email to manager if threshold is breached."""
    return check_and_trigger_manager_alert(product_id)

