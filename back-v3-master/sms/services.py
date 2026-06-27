# sms/services.py
from celery import shared_task
from django.conf import settings
# from twilio.rest import Client
# from twilio.base.exceptions import TwilioRestException
import logging

logger = logging.getLogger(__name__)

# @shared_task(bind=True, max_retries=3)
# def send_sms(self, phone_number: str, message: str, subject: str = 'Notification'):
#     """Generic async task to send SMS via Twilio."""
#     try:
#         client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
#         message_obj = client.messages.create(
#             body=message,
#             from_=settings.TWILIO_PHONE_NUMBER,
#             to=str(phone_number)
#         )
#         logger.info(f"SMS sent to {phone_number}: SID {message_obj.sid}, Subject: {subject}")
#     except TwilioRestException as e:
#         logger.error(f"SMS failed for {phone_number}: {e}")
#         self.retry(countdown=300)  # Retry after 5 minutes
#     except Exception as e:
#         logger.error(f"Unexpected SMS error for {phone_number}: {e}")
#         raise


@shared_task(bind=True, max_retries=0)          # no retries for testing
def send_sms(self, phone_number: str, message: str, subject: str = 'Notification'):
    """
    **TEST ONLY** – prints the SMS to the console.
    """
    print("\n" + "="*60)
    print(f"SMS to {phone_number}")
    print(f"Subject: {subject}")
    print("-" * 60)
    print(message)
    print("="*60 + "\n")
    logger.info(f"FAKE SMS → {phone_number} | {subject}")