from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from django.utils import timezone
from django.shortcuts import get_object_or_404
import logging
from django.db import transaction


from servicing.authentications.webhook_payment_auth import HMACWebhookAuthentication

from .models import EmailOutbox, RelatedParty, Loan, PaymentRequest, PaymentHistory
from .serializers import (
    RelatedPartySerializer,
    LoanSerializer,
    PaymentRequestSerializer,
    PaymentHistorySerializer,
)
from .email_notifications import (
    send_payment_confirmation_email,
)

logger = logging.getLogger('sync_logger')


class RelatedPartyViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Related Parties with CRUD operations."""

    queryset = RelatedParty.objects.all()
    serializer_class = RelatedPartySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Filter to show only related parties for the authenticated user."""
        user = self.request.user
        if user.is_staff:
            return self.queryset
        return self.queryset.filter(user=user)

    def perform_create(self, serializer):
        """Set user to current authenticated user when creating."""
        serializer.save(user=self.request.user)

class LoanViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Loans with CRUD operations."""

    queryset = Loan.objects.all()
    serializer_class = LoanSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Filter to show only loans for the authenticated user's contacts."""
        user = self.request.user
        if user.is_staff:
            return self.queryset
        return self.queryset.filter(contact__user=user)

    @action(detail=True, methods=['get'])
    def payment_requests(self, request, pk=None):
        """Get all payment requests for this loan."""
        loan = self.get_object()
        payment_requests = loan.payment_requests.all()
        serializer = PaymentRequestSerializer(payment_requests, many=True)
        return Response(serializer.data)

    @action(detail=True, url_path='initiate-payment-request', methods=['post'])
    def initiate_payment_request(self, request, pk=None):
        """
        Process a payment for this loan by creating a PaymentRequest.

        Expected request data:
        - payment_amount: Decimal
        - payment_frequency: str
        - payment_implementation: str (optional, default: 'stripe')
        - payment_mode: str (optional, default: 'ach')
        """
        loan = self.get_object()
        user = request.user
        data = request.data.copy()

        # Validate required fields
        if 'payment_amount' not in data:
            raise ValidationError({'payment_amount': 'This field is required.'})
        if 'payment_frequency' not in data:
            raise ValidationError({'payment_frequency': 'This field is required.'})

        # Set required fields from request or defaults
        data['loan'] = str(loan.id)
        data['request_raised_by'] = str(user.id)
        # Set default values if not provided
        data.setdefault('payment_implementation', 'stripe')
        data.setdefault('payment_mode', 'ach')
        data.setdefault('status', 'initiated')
        # payment_amount and payment_frequency should be provided by client
        # Assume that we make a 3rd party Vendor call here to initiate payment processing request
        serializer = PaymentRequestSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get'])
    def payment_history(self, request, pk=None):
        """Get payment history for this loan."""
        loan = self.get_object()
        history = loan.payment_histories.all()
        serializer = PaymentHistorySerializer(history, many=True)
        return Response(serializer.data)
    
    @action(
        detail=True,
        methods=['post'],
        url_path='payment-webhook',
        authentication_classes=[HMACWebhookAuthentication],
        permission_classes=[],
    )
    def payment_webhook(self, request, pk=None):
        """
        Webhook endpoint to update payment request status.

        This endpoint is called by external payment processors to notify
        of successful or failed payments. It requires HMAC signature
        verification or a valid webhook token.

        Expected request body:
        {
            "payment_request_id": "uuid-string",
            "status": "completed" or "failed",
            "status_changed_at": "ISO datetime (optional)"
        }

        Headers:
        - X-Webhook-Signature: HMAC SHA256 signature of request body
        OR
        - X-Webhook-Token: Webhook authentication token
        """
        try:
            logger.info("Received payment notification from webhook")
            payment_request_id = pk
            loan_id = request.data.get('loan_id')
            new_status = request.data.get('status')

            # Validate required fields
            if not payment_request_id:
                return Response(
                    {'detail': 'Missing payment_request_id'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if new_status not in ['completed', 'cancelled']:
                return Response(
                    {'detail': "Status must be 'completed' or 'cancelled'"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Get payment request
            payment_request = get_object_or_404(
                PaymentRequest, id=payment_request_id, loan_id=loan_id
            )

            # Check if request can be updated
            if payment_request.status in ['completed', 'cancelled']:
                return Response(
                    {'detail': 'PaymentRequest already processed'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Update status
            payment_request.status = new_status
            payment_request.status_changed_at = request.data.get(
                'status_changed_at'
            ) or timezone.now()
            payment_request.save()

            PaymentHistory.objects.create(
                payment_amount=payment_request.payment_amount,
                payment_request=payment_request,
                loan=payment_request.loan,
            )

            # Send confirmation email
            related_party = payment_request.loan.contact
            try:
                send_payment_confirmation_email.delay(payment_request.id, related_party.id)
            except Exception as e:
                logger.error(f"Failed to queue payment confirmation email: {str(e)}")

                with transaction.atomic():
                    # Fallback to create EmailOutbox entry for retrying later
                    EmailOutbox.objects.create(
                        email_type=EmailOutbox.PAYMENT_CONFIRMATION,
                        payment_request=payment_request,
                        related_party=related_party,
                        last_error=str(e),
                    )
                logger.warning(
                    f"Created EmailOutbox entry for payment request {payment_request.id}")

            return Response({"message": "Payment status updated!"}, status=status.HTTP_200_OK)

        except PaymentRequest.DoesNotExist:
            return Response(
                {'detail': 'PaymentRequest not found'},
                status=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            logger.error(f"Error processing webhook: {str(e)}")
            return Response(
                {'detail': 'Internal server error'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PaymentRequestViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing Payment Requests.
    Provides CRUD operations for payment requests.
    """
    queryset = PaymentRequest.objects.all()
    serializer_class = PaymentRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Filter to show only payment requests created by the authenticated user"""
        user = self.request.user
        if user.is_staff:
            return PaymentRequest.objects.all()
        return PaymentRequest.objects.filter(request_raised_by=user)

    def perform_create(self, serializer):
        """Set the request_raised_by to the current user"""
        serializer.save(request_raised_by=self.request.user)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel a payment request"""
        payment_request = self.get_object()
        if payment_request.status not in ['completed', 'cancelled']:
            payment_request.status = 'cancelled'
            payment_request.save()
            serializer = self.get_serializer(payment_request)
            return Response(serializer.data)
        return Response(
            {'error': 'Cannot cancel a completed or already cancelled request'},
            status=status.HTTP_400_BAD_REQUEST,
        )


class PaymentHistoryViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing Payment History.
    Provides CRUD operations for payment history records.
    """
    queryset = PaymentHistory.objects.all()
    serializer_class = PaymentHistorySerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'head', 'options']  # Read-only viewset

    def get_queryset(self):
        """Filter to show only payment history for the authenticated user's loans"""
        user = self.request.user
        if user.is_staff:
            return PaymentHistory.objects.all()
        return PaymentHistory.objects.filter(loan__contact__user=user)
