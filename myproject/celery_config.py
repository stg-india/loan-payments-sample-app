import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myproject.settings")

app = Celery("myproject")

app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

CELERY_TASK_ROUTES = {
    "servicing.email_notifications.send_payment_confirmation_email": {
        "queue": "push_emails_notifications"
    }
}

CELERY_BEAT_SCHEDULE = {
    "dispatch-pending-emails": {
        "task": "servicing.email_notifications.dispatch_pending_emails",
        "schedule": 300,  # every 5 minutes
    }
}