from django.db import models
from django.conf import settings
import uuid


class DateTimeModel(models.Model): # Base model
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class RelatedParty(DateTimeModel):
    """Model representing a related party associated with a user"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='related_parties',
        blank=True,
        null=True
    )
    
    class Meta:
        verbose_name_plural = 'Related Parties'
        ordering = ['last_name', 'first_name']
    
    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Loan(DateTimeModel):
    """Model representing a loan"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    loan_number = models.CharField(max_length=50, unique=True)
    approved_amount = models.DecimalField(max_digits=12, decimal_places=2)
    disbursed_amount = models.DecimalField(max_digits=12, decimal_places=2)
    outstanding_amount = models.DecimalField(max_digits=12, decimal_places=2)
    loan_payment_amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_due_date = models.DateField(blank=True, null=True)
    contact = models.ForeignKey(
        RelatedParty,
        on_delete=models.CASCADE,
        related_name='loans'
    )
    
    class Meta:
        ordering = ['-payment_due_date']
    
    def __str__(self):
        return f"Loan {self.loan_number}"


class PaymentRequest(models.Model):
    """Model representing a payment request for a loan"""
    
    PAYMENT_IMPLEMENTATION_CHOICES = [
        ('stripe', 'Stripe'),
    ]
    
    PAYMENT_MODE_CHOICES = [
        ('ach', 'ACH'),
    ]
    
    STATUS_CHOICES = [
        ('initiated', 'Initiated'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    PAYMENT_FREQUENCY_CHOICES = [
        ('one_time', 'One Time'),
        ('monthly', 'Monthly'),
        ('weekly', 'Weekly'),
        ('bi-weekly', 'Bi-Weekly'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment_implementation = models.CharField(
        max_length=20,
        choices=PAYMENT_IMPLEMENTATION_CHOICES,
        default='stripe'
    )
    payment_mode = models.CharField(
        max_length=20,
        choices=PAYMENT_MODE_CHOICES,
        default='ach'
    )
    payment_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='initiated'
    )
    status_changed_at = models.DateTimeField(blank=True, null=True)
    payment_frequency = models.CharField(
        max_length=20,
        choices=PAYMENT_FREQUENCY_CHOICES
    )
    loan = models.ForeignKey(
        Loan,
        on_delete=models.CASCADE,
        related_name='payment_requests'
    )
    payment_date = models.DateField(blank=True, null=True)
    next_payment_date = models.DateField(blank=True, null=True)
    created = models.DateTimeField(auto_now_add=True)
    request_raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='payment_requests'
    )
    email_sent = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['-created']
    
    def __str__(self):
        return f"Payment Request {self.id} - {self.loan.loan_number}"


class PaymentHistory(models.Model):
    """Model representing payment history for a loan"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment_amount = models.DecimalField(max_digits=12, decimal_places=2)
    processed_at = models.DateTimeField(auto_now_add=True)
    payment_request = models.ForeignKey(
        PaymentRequest,
        on_delete=models.CASCADE,
        related_name='payment_histories'
    )
    loan = models.ForeignKey(
        Loan,
        on_delete=models.CASCADE,
        related_name='payment_histories'
    )
    
    class Meta:
        verbose_name_plural = 'Payment Histories'
        ordering = ['-processed_at']
    
    def __str__(self):
        return f"Payment {self.id} - {self.loan.loan_number}"


class EmailOutbox(models.Model):
    PAYMENT_CONFIRMATION = "payment_confirmation"

    EMAIL_TYPE_CHOICES = [
        (PAYMENT_CONFIRMATION, "Payment Confirmation"),
    ]

    email_type = models.CharField(max_length=64, choices=EMAIL_TYPE_CHOICES)
    payment_request = models.ForeignKey("PaymentRequest", on_delete=models.CASCADE)
    related_party = models.ForeignKey("RelatedParty", on_delete=models.CASCADE)

    status = models.CharField(
        max_length=20,
        choices=[
            ("pending", "Pending"),
            ("processing", "Processing"),
            ("sent", "Sent"),
            ("failed", "Failed"),
        ],
        default="pending",
    )

    retries = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)