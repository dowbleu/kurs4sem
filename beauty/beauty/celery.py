from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'beauty.settings')

app = Celery('beauty')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

app.conf.beat_schedule = {
    'send-booking-reminders-hourly': {
        'task': 'salon.tasks.send_booking_reminders',
        'schedule': crontab(minute=0),
    },
    'send-daily-statistics': {
        'task': 'salon.tasks.send_daily_statistics_email',
        'schedule': crontab(hour=9, minute=0),
    },
    'cancel-expired-pending-bookings': {
        'task': 'salon.tasks.cancel_expired_pending_bookings',
        'schedule': crontab(hour=3, minute=0),
    },
}
