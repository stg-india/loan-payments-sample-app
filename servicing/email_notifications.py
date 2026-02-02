"""
Email notification utilities for payment processing.
"""

from celery import shared_task
from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from django.utils.html import strip_tags
from django.core.exceptions import ObjectDoesNotExist
from .models import EmailOutbox

import logging

from servicing.models import PaymentRequest, RelatedParty

logger = logging.getLogger('async_logger')


@shared_task(
    bind=True,
    queue="push_emails_notifications",
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 3, "countdown": 10},
)
def send_payment_confirmation_email(self, payment_request_id, related_party_id):
    """
    Send payment confirmation email to the related party.

    Args:
        payment_request: The PaymentRequest instance
        related_party: The RelatedParty instance with the recipient email

    Returns:
        Boolean indicating if email was sent successfully
    """
    try:
        payment_request = PaymentRequest.objects.get(id=payment_request_id)
        related_party = RelatedParty.objects.get(id=related_party_id)
    except ObjectDoesNotExist:
        logger.error(F"Error occur while fetching payment request:{payment_request_id} or related party:{related_party_id}")

    if payment_request.email_sent:
        logger.info(
            f"Email already sent for payment request {payment_request.id}"
        )
        return True
    
    if not related_party.email:
        logger.warning(
            f"Cannot send email: RelatedParty {related_party.id} has no email address"
        )
        return False

    try:
        subject = f'Payment Confirmation - Loan Payment {payment_request.get_status_display().upper()}'

        context = {
            'related_party_name': f"{related_party.first_name} {related_party.last_name}",
            'loan_number': payment_request.loan.loan_number,
            'payment_amount': payment_request.payment_amount,
            'payment_date': payment_request.payment_date or 'Pending',
            'payment_method': payment_request.payment_mode.upper(),
            'status': payment_request.get_status_display(),
            'support_email': settings.DEFAULT_FROM_EMAIL,
        }

        # Try to render HTML template
        html_message = None
        try:
            html_message = render_to_string(
                'emails/payment_confirmation.html', context
            )
        except Exception as e:
            logger.warning(f"Could not render email template: {e}")

        # Plain text message
        text_message = f"""
            Dear {context['related_party_name']},

            Payment Details:
            - Loan Number: {context['loan_number']}
            - Payment Amount: Rs.{context['payment_amount']}
            - Payment Method: {context['payment_method']}
            - Status: {context['status']}

            If you have any questions, please contact us at {context['support_email']}.

            Best regards,
            Loan Payments Team
        """.strip()

        # Send email
        if html_message:
            msg = EmailMultiAlternatives(
                subject=subject,
                body=text_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[related_party.email],
            )
            msg.attach_alternative(html_message, 'text/html')
            msg.send()
        else:
            send_mail(
                subject=subject,
                message=text_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[related_party.email],
                fail_silently=False,
            )
        EmailOutbox.objects.filter(payment_request_id=payment_request_id).update(status="sent")

        payment_request.email_sent = True
        payment_request.save()

        logger.info(
            f"Payment confirmation email sent to {related_party.email} "
            f"for payment request {payment_request.id}"
        )
        return True

    except Exception as e:
        logger.error(
            f"Failed to send payment confirmation email to {related_party.email}: {str(e)}"
        )
        return False

@shared_task
def dispatch_pending_emails():
    try:
        pending = EmailOutbox.objects.filter(status="pending")
        logger.info(f"Dispatching pending email notifications: {pending.count()}")

        for email in pending:
            try:
                send_payment_confirmation_email.delay(
                    email.payment_request_id,
                    email.related_party_id,
                )
                email.status = "processing"
                email.save(update_fields=["status"])
            except Exception as e:
                email.retries += 1
                email.last_error = str(e)
                email.save(update_fields=["retries", "last_error"])
        logger.info("Finished dispatching pending email notifications")
    except Exception as e:
        logger.error(f"Error dispatching pending emails: {str(e)}")