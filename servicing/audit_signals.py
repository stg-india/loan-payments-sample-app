"""
Django signals for audit logging.
These signals automatically track changes to RelatedParty, Loan, and PaymentRequest models.
"""

from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from .models import RelatedParty, Loan, PaymentRequest
from .audit_models import AuditLog
import json
from decimal import Decimal


def serialize_value(value):
    """
    Serialize model field values to JSON-compatible format.
    """
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (list, dict)):
        return value
    return str(value)


def get_model_data(instance):
    """
    Extract field data from a model instance.
    Returns a dictionary of field values.
    """
    data = {}
    for field in instance._meta.fields:
        value = getattr(instance, field.name)
        data[field.name] = serialize_value(value)
    return data


def get_ip_address(request):
    """
    Extract client IP address from request.
    """
    if request is None:
        return None

    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def get_user_agent(request):
    """
    Extract user agent from request.
    """
    if request is None:
        return None
    return request.META.get('HTTP_USER_AGENT', '')


# Dictionary to store pre-save state for detecting changes
_pre_save_state = {}


@receiver(pre_save, sender=RelatedParty)
@receiver(pre_save, sender=Loan)
@receiver(pre_save, sender=PaymentRequest)
def audit_pre_save(sender, instance, **kwargs):
    """
    Store the state before saving to detect what changed.
    """
    if instance.pk:  # Only for updates, not creates
        try:
            old_instance = sender.objects.get(pk=instance.pk)
            _pre_save_state[f"{sender.__name__}:{instance.pk}"] = get_model_data(
                old_instance
            )
        except sender.DoesNotExist:
            pass


@receiver(post_save, sender=RelatedParty)
@receiver(post_save, sender=Loan)
@receiver(post_save, sender=PaymentRequest)
def audit_post_save(sender, instance, created, **kwargs):
    """
    Create audit log entry after saving.
    """
    action = 'create' if created else 'update'

    old_values = None
    new_values = get_model_data(instance)

    if not created:
        state_key = f"{sender.__name__}:{instance.pk}"
        old_values = _pre_save_state.pop(state_key, None)

    # Get request from thread-local storage if available
    request = getattr(instance, '_audit_request', None)
    user = getattr(instance, 'request_raised_by', None) if instance else None

    AuditLog.objects.create(
        action=action,
        object_id=str(instance.pk),
        old_values=old_values,
        new_values=new_values,
        user=user if user and user.is_authenticated else None,
        ip_address=get_ip_address(request),
        user_agent=get_user_agent(request),
    )


@receiver(post_delete, sender=RelatedParty)
@receiver(post_delete, sender=Loan)
@receiver(post_delete, sender=PaymentRequest)
def audit_post_delete(sender, instance, **kwargs):
    """
    Create audit log entry after deletion.
    """
    old_values = get_model_data(instance)

    request = getattr(instance, '_audit_request', None)
    user = getattr(request, 'user', None) if request else None

    AuditLog.objects.create(
        action='delete',
        object_id=str(instance.pk),
        old_values=old_values,
        new_values=None,
        user=user if user and user.is_authenticated else None,
        ip_address=get_ip_address(request),
        user_agent=get_user_agent(request),
    )
