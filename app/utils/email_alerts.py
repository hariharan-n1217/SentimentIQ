"""
app/utils/email_alerts.py
─────────────────────────────────────────────────────────────────
Automated Asynchronous Email Alert System for SentimentIQ.
Monitors product sentiment distribution and recurring problem aspects.
Triggers alert emails to the product creator (Manager) when:
  - Negative review percentage exceeds 35%
  - Critical/High severity problem aspects are detected (e.g. Durability, Battery, Sizing)
Uses background threading to guarantee zero latency on user review submission.
"""
import logging
import threading
from flask import current_app, render_template_string
from flask_mail import Message

from app import mail
from app.models import Product
from app.ml.aspect_detector import detect_problems

logger = logging.getLogger(__name__)

EMAIL_HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 20px; color: #1e293b; }
    .email-container { max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 16px rgba(0,0,0,0.06); }
    .email-header { background: linear-gradient(135deg, #dc143c 0%, #991b1b 100%); padding: 24px 30px; color: #ffffff; text-align: left; }
    .email-header h1 { margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.02em; display: flex; align-items: center; gap: 8px; }
    .email-header p { margin: 6px 0 0; font-size: 13px; opacity: 0.9; }
    .email-body { padding: 30px; }
    .alert-banner { background: #fff1f2; border: 1.5px solid #fecdd3; border-radius: 8px; padding: 16px 20px; margin-bottom: 24px; color: #9f1239; }
    .alert-title { font-weight: 700; font-size: 15px; margin-bottom: 4px; }
    .alert-desc { font-size: 13px; line-height: 1.5; margin: 0; }
    .metric-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 24px; text-align: center; }
    .metric-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; }
    .metric-val { font-size: 22px; font-weight: 800; }
    .metric-label { font-size: 11px; text-transform: uppercase; font-weight: 600; color: #64748b; margin-top: 4px; }
    .aspect-section { margin-top: 20px; }
    .aspect-badge { display: inline-block; background: #fee2e2; color: #991b1b; padding: 4px 10px; border-radius: 20px; font-size: 12px; font-weight: 600; margin-right: 6px; margin-bottom: 6px; }
    .aspect-table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 13px; }
    .aspect-table th, .aspect-table td { padding: 8px 12px; text-align: left; border-bottom: 1px solid #f1f5f9; }
    .aspect-table th { background: #f8fafc; color: #475569; font-weight: 600; font-size: 11px; text-transform: uppercase; }
    .cta-btn { display: inline-block; background: #dc143c; color: #ffffff !important; padding: 12px 24px; border-radius: 6px; font-weight: 700; text-decoration: none; font-size: 14px; margin-top: 24px; }
    .email-footer { background: #f8fafc; padding: 16px 30px; font-size: 11px; color: #94a3b8; text-align: center; border-top: 1px solid #e2e8f0; }
  </style>
</head>
<body>
  <div class="email-container">
    <div class="email-header">
      <h1>🚨 SentimentIQ Manager Alert</h1>
      <p>Automated Sentinel: High Negative Reviews Detected</p>
    </div>
    <div class="email-body">
      <div class="alert-banner">
        <div class="alert-title">⚠ Action Required: {{ product_name }}</div>
        <div class="alert-desc">
          Your product has reached <strong>{{ neg_pct }}%</strong> negative feedback, exceeding the 35% enterprise threshold.
        </div>
      </div>

      <p style="font-size: 14px; color: #475569; margin-top: 0;">
        Hello <strong>{{ manager_name }}</strong>,<br>
        Our real-time NLP engine has detected an escalation in customer complaints for <strong>{{ product_name }}</strong>. Here is the current sentiment telemetry:
      </p>

      <div class="metric-grid">
        <div class="metric-card">
          <div class="metric-val" style="color: #0f172a;">{{ total_reviews }}</div>
          <div class="metric-label">Total Reviews</div>
        </div>
        <div class="metric-card">
          <div class="metric-val" style="color: #dc143c;">{{ neg_pct }}%</div>
          <div class="metric-label">Negative Ratio</div>
        </div>
        <div class="metric-card">
          <div class="metric-val" style="color: #10b981;">{{ pos_pct }}%</div>
          <div class="metric-label">Positive Ratio</div>
        </div>
      </div>

      {% if problems %}
      <div class="aspect-section">
        <h3 style="font-size: 14px; color: #0f172a; margin-bottom: 8px;">Top Recurring Problem Aspects Detected:</h3>
        <table class="aspect-table">
          <thead>
            <tr>
              <th>Aspect Issue</th>
              <th>Mentions</th>
              <th>Severity</th>
              <th>Keywords</th>
            </tr>
          </thead>
          <tbody>
            {% for p in problems %}
            <tr>
              <td><strong>{{ p.aspect }}</strong></td>
              <td>{{ p.count }}</td>
              <td><span style="color: {% if p.severity == 'critical' %}#dc143c{% elif p.severity == 'high' %}#ea580c{% else %}#ca8a04{% endif %}; font-weight: 700; text-transform: uppercase; font-size: 11px;">{{ p.severity }}</span></td>
              <td style="color: #64748b;">{{ p.keywords[:3]|join(', ') }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
      {% endif %}

      <div style="text-align: center;">
        <a href="{{ dashboard_url }}" class="cta-btn">Open Manager Analytics Dashboard</a>
      </div>
    </div>
    <div class="email-footer">
      Sent automatically by SentimentIQ Automated Quality Monitor for {{ manager_email }}.<br>
      © 2026 SentimentIQ Enterprise AI Analytics. All rights reserved.
    </div>
  </div>
</body>
</html>
"""


def _send_async_email(app, msg: Message, recipient: str, product_name: str):
    """Worker function executed in a separate daemon thread."""
    with app.app_context():
        try:
            # Check if mail username is dummy/unset
            mail_user = app.config.get("MAIL_USERNAME")
            if not mail_user or mail_user.startswith("your-") or mail_user == "user@example.com":
                logger.info(
                    f"[Email Alert] (Simulated Send) SMTP credentials not configured in .env. "
                    f"Alert email prepared for {recipient} regarding product '{product_name}'."
                )
                return

            mail.send(msg)
            logger.info(f"[Email Alert] Alert email successfully sent to {recipient} for '{product_name}'.")
        except Exception as exc:
            logger.warning(f"[Email Alert] Failed to send email alert to {recipient} ({exc}).")


def check_and_trigger_manager_alert(product_id: int):
    """
    Evaluates product sentiment metrics and problem aspects.
    If negative reviews > 35% or critical/high severity problems exist,
    dispatches an asynchronous email alert to the product manager.
    """
    try:
        product = Product.query.get(product_id)
        if not product or not product.reviews:
            return

        reviews = product.reviews
        total = len(reviews)
        if total < 3:
            # Need minimum sample size
            return

        neg_count = sum(1 for r in reviews if r.sentiment_label == "Negative")
        pos_count = sum(1 for r in reviews if r.sentiment_label == "Positive")
        neg_pct = round((neg_count / total) * 100, 1)
        pos_pct = round((pos_count / total) * 100, 1)

        # Detect problem aspects
        problem_aspects = detect_problems(reviews, product_category=product.category)
        has_critical = any(p.get("severity") in ["critical", "high"] for p in problem_aspects)

        # Trigger if negative pct > 35% or critical problem detected
        if neg_pct > 35.0 or has_critical:
            recipient = None
            manager_name = "Product Manager"
            if product.creator and product.creator.email:
                recipient = product.creator.email
                manager_name = product.creator.full_name or product.creator.username
            else:
                recipient = current_app.config.get("MAIL_DEFAULT_SENDER") or "manager@sentimentiq.local"

            dashboard_url = "http://127.0.0.1:5000/dashboard/"

            rendered_html = render_template_string(
                EMAIL_HTML_TEMPLATE,
                product_name=product.name,
                manager_name=manager_name,
                manager_email=recipient,
                total_reviews=total,
                neg_pct=neg_pct,
                pos_pct=pos_pct,
                problems=problem_aspects[:5],
                dashboard_url=dashboard_url,
            )

            msg = Message(
                subject=f"🚨 [SentimentIQ Alert] High Negative Feedback on '{product.name}' ({neg_pct}%)",
                recipients=[recipient],
                html=rendered_html,
            )

            # Dispatch in daemon thread
            app = current_app._get_current_object()
            t = threading.Thread(
                target=_send_async_email,
                args=(app, msg, recipient, product.name),
                daemon=True,
            )
            t.start()
            logger.info(f"[Email Alert] Alert thread initiated for '{product.name}' -> {recipient}")

    except Exception as e:
        logger.error(f"[Email Alert] Failed to run alert monitor check: {e}")


