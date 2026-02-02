"""
Audit logging models for tracking changes to critical entities.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class AuditLog(models.Model):
    """
    Audit log model for tracking all changes to critical models.
    """

    ACTION_CHOICES = [
        ('create', 'Create'),
        ('update', 'Update'),
        ('delete', 'Delete'),
    ]

    id = models.AutoField(primary_key=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs'
    )

    object_id = models.CharField(max_length=255)

    # Store object data before and after changes
    old_values = models.JSONField(null=True, blank=True)
    new_values = models.JSONField(null=True, blank=True)

    # IP address and user agent for additional tracking
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)

    class Meta:
        verbose_name_plural = 'Audit Logs'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['object_id']),
            models.Index(fields=['timestamp']),
            models.Index(fields=['user', 'timestamp']),
        ]

    def __str__(self):
        return (
            f"{self.action.upper()} "
            f"({self.object_id}) by {self.user or 'System'}"
        )

    def get_changed_fields(self):
        """
        Get a dictionary of fields that changed.
        Returns only the fields that differ between old_values and new_values.
        """
        if not self.old_values or not self.new_values:
            return {}

        changed = {}
        all_keys = set(self.old_values.keys()) | set(self.new_values.keys())

        for key in all_keys:
            old = self.old_values.get(key)
            new = self.new_values.get(key)
            if old != new:
                changed[key] = {'old': old, 'new': new}

        return changed
