"""
Serializers for REST API endpoints.
Handles data validation and transformation for models.
"""

from rest_framework import serializers
from .models import RelatedParty, Loan, PaymentRequest, PaymentHistory


class RelatedPartySerializer(serializers.ModelSerializer):
    """Serializer for RelatedParty model with validation."""

    class Meta:
        model = RelatedParty
        fields = ['id', 'first_name', 'last_name', 'email', 'phone', 'user']
        read_only_fields = ['id']

    def validate_email(self, value):
        """Validate email format if provided."""
        if value and not isinstance(value, str):
            raise serializers.ValidationError('Email must be a valid string.')
        return value

    def validate_phone(self, value):
        """Validate phone format if provided."""
        if value and not isinstance(value, str):
            raise serializers.ValidationError('Phone must be a valid string.')
        return value


class LoanSerializer(serializers.ModelSerializer):
    """Serializer for Loan model with contact details."""

    contact_name = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = [
            'id',
            'loan_number',
            'approved_amount',
            'disbursed_amount',
            'outstanding_amount',
            'loan_payment_amount',
            'payment_due_date',
            'contact',
            'contact_name',
        ]
        read_only_fields = ['id']
    
    def get_contact_name(self, obj):
        """Get full name of related party contact."""
        return f"{obj.contact.first_name} {obj.contact.last_name}"

    def validate_approved_amount(self, value):
        """Validate that approved amount is positive."""
        if value < 0:
            raise serializers.ValidationError('Approved amount cannot be negative.')
        return value

    def validate_loan_number(self, value):
        """Validate that loan number is not empty."""
        if not value or not value.strip():
            raise serializers.ValidationError('Loan number cannot be empty.')
        return value


class PaymentRequestSerializer(serializers.ModelSerializer):
    """Serializer for PaymentRequest model with nested details."""

    loan_number = serializers.CharField(source='loan.loan_number', read_only=True)
    raised_by_username = serializers.CharField(
        source='request_raised_by.username', read_only=True
    )

    class Meta:
        model = PaymentRequest
        fields = [
            'id',
            'payment_implementation',
            'payment_mode',
            'payment_amount',
            'status',
            'status_changed_at',
            'payment_frequency',
            'loan',
            'loan_number',
            'payment_date',
            'next_payment_date',
            'created',
            'request_raised_by',
            'raised_by_username',
        ]
        read_only_fields = ['id', 'created']

    def validate_payment_amount(self, value):
        """Validate that payment amount is positive."""
        if value <= 0:
            raise serializers.ValidationError('Payment amount must be greater than zero.')
        return value

    def validate_payment_frequency(self, value):
        """Validate payment frequency is valid."""
        valid_frequencies = [choice[0] for choice in PaymentRequest.PAYMENT_FREQUENCY_CHOICES]
        if value not in valid_frequencies:
            raise serializers.ValidationError(
                f'Payment frequency must be one of: {", ".join(valid_frequencies)}'
            )
        return value


class PaymentHistorySerializer(serializers.ModelSerializer):
    """Serializer for PaymentHistory model with related details."""

    loan_number = serializers.CharField(source='loan.loan_number', read_only=True)
    payment_request_id = serializers.UUIDField(
        source='payment_request.id', read_only=True
    )

    class Meta:
        model = PaymentHistory
        fields = [
            'id',
            'payment_amount',
            'processed_at',
            'payment_request',
            'payment_request_id',
            'loan',
            'loan_number',
        ]
        read_only_fields = ['id', 'processed_at']
