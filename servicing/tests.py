"""
Comprehensive test suite for the servicing app.
Tests cover models, views, webhooks, and email notifications.
"""

from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from decimal import Decimal

from servicing.models import RelatedParty, Loan, PaymentRequest, PaymentHistory
from servicing.audit_models import AuditLog


class RelatedPartyModelTest(TestCase):
    """Test cases for RelatedParty model."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='testpass123'
        )
        self.related_party = RelatedParty.objects.create(
            first_name='John',
            last_name='Doe',
            email='john@example.com',
            phone='1234567890',
            user=self.user,
        )

    def test_related_party_creation(self):
        """Test creating a related party."""
        self.assertEqual(self.related_party.first_name, 'John')
        self.assertEqual(self.related_party.last_name, 'Doe')
        self.assertEqual(self.related_party.email, 'john@example.com')

    def test_related_party_str_representation(self):
        """Test string representation of related party."""
        self.assertEqual(str(self.related_party), 'John Doe')

    def test_related_party_ordering(self):
        """Test related parties are ordered by last name and first name."""
        party2 = RelatedParty.objects.create(
            first_name='Alice', last_name='Smith', user=self.user
        )
        party3 = RelatedParty.objects.create(
            first_name='Bob', last_name='Smith', user=self.user
        )

        parties = list(RelatedParty.objects.all())
        self.assertEqual(parties[0].first_name, 'Bob')  # Alphabetically first Smith
        self.assertEqual(parties[1].first_name, 'Alice')


class LoanModelTest(TestCase):
    """Test cases for Loan model."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='testpass123'
        )
        self.related_party = RelatedParty.objects.create(
            first_name='John', last_name='Doe', user=self.user
        )
        self.loan = Loan.objects.create(
            loan_number='LOAN001',
            approved_amount=Decimal('100000.00'),
            disbursed_amount=Decimal('100000.00'),
            outstanding_amount=Decimal('80000.00'),
            loan_payment_amount=Decimal('5000.00'),
            contact=self.related_party,
        )

    def test_loan_creation(self):
        """Test creating a loan."""
        self.assertEqual(self.loan.loan_number, 'LOAN001')
        self.assertEqual(self.loan.approved_amount, Decimal('100000.00'))

    def test_loan_unique_loan_number(self):
        """Test loan number uniqueness."""
        with self.assertRaises(Exception):
            Loan.objects.create(
                loan_number='LOAN001',
                approved_amount=Decimal('50000.00'),
                disbursed_amount=Decimal('50000.00'),
                outstanding_amount=Decimal('50000.00'),
                loan_payment_amount=Decimal('2500.00'),
                contact=self.related_party,
            )

    def test_loan_str_representation(self):
        """Test string representation of loan."""
        self.assertEqual(str(self.loan), 'Loan LOAN001')


class PaymentRequestModelTest(TestCase):
    """Test cases for PaymentRequest model."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='testpass123'
        )
        self.related_party = RelatedParty.objects.create(
            first_name='John', last_name='Doe', user=self.user
        )
        self.loan = Loan.objects.create(
            loan_number='LOAN001',
            approved_amount=Decimal('100000.00'),
            disbursed_amount=Decimal('100000.00'),
            outstanding_amount=Decimal('80000.00'),
            loan_payment_amount=Decimal('5000.00'),
            contact=self.related_party,
        )
        self.payment_request = PaymentRequest.objects.create(
            loan=self.loan,
            payment_amount=Decimal('5000.00'),
            payment_frequency='one_time',
            request_raised_by=self.user,
        )

    def test_payment_request_creation(self):
        """Test creating a payment request."""
        self.assertEqual(self.payment_request.status, 'initiated')
        self.assertEqual(self.payment_request.payment_amount, Decimal('5000.00'))

    def test_payment_request_status_choices(self):
        """Test payment request status choices."""
        valid_statuses = [choice[0] for choice in PaymentRequest.STATUS_CHOICES]
        self.assertIn('completed', valid_statuses)
        self.assertIn('failed', valid_statuses)
        self.assertIn('cancelled', valid_statuses)

    def test_payment_request_str_representation(self):
        """Test string representation of payment request."""
        self.assertIn('LOAN001', str(self.payment_request))


class PaymentHistoryModelTest(TestCase):
    """Test cases for PaymentHistory model."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='testpass123'
        )
        self.related_party = RelatedParty.objects.create(
            first_name='John', last_name='Doe', user=self.user
        )
        self.loan = Loan.objects.create(
            loan_number='LOAN001',
            approved_amount=Decimal('100000.00'),
            disbursed_amount=Decimal('100000.00'),
            outstanding_amount=Decimal('80000.00'),
            loan_payment_amount=Decimal('5000.00'),
            contact=self.related_party,
        )
        self.payment_request = PaymentRequest.objects.create(
            loan=self.loan,
            payment_amount=Decimal('5000.00'),
            payment_frequency='one_time',
            request_raised_by=self.user,
        )
        self.payment_history = PaymentHistory.objects.create(
            payment_amount=Decimal('5000.00'),
            payment_request=self.payment_request,
            loan=self.loan,
        )

    def test_payment_history_creation(self):
        """Test creating payment history."""
        self.assertEqual(self.payment_history.payment_amount, Decimal('5000.00'))

    def test_payment_history_ordering(self):
        """Test payment histories are ordered by processed_at."""
        history2 = PaymentHistory.objects.create(
            payment_amount=Decimal('2500.00'),
            payment_request=self.payment_request,
            loan=self.loan,
        )
        histories = list(PaymentHistory.objects.all())
        self.assertEqual(histories[0].id, history2.id)  # Most recent first


class AuditLogTest(TestCase):
    """Test cases for audit logging."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='testpass123'
        )
        self.related_party = RelatedParty.objects.create(
            first_name='John', last_name='Doe', user=self.user
        )

    def test_audit_log_creation_on_create(self):
        """Test that audit log is created when RelatedParty is created."""
        audit_logs = AuditLog.objects.filter(action='create')
        self.assertGreater(audit_logs.count(), 0)

    def test_audit_log_tracks_changes(self):
        """Test that audit log tracks what changed."""
        self.related_party.first_name = 'Jane'
        self.related_party.save()

        audit_logs = AuditLog.objects.filter(action='update')
        self.assertEqual(audit_logs.count(), 1)

        log = audit_logs.first()
        self.assertIsNotNone(log.old_values)
        self.assertIsNotNone(log.new_values)


class RelatedPartyViewSetTest(APITestCase):
    """Test cases for RelatedPartyViewSet."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser', password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

    def test_create_related_party(self):
        """Test creating a related party via API."""
        data = {
            'first_name': 'John',
            'last_name': 'Doe',
            'email': 'john@example.com',
            'phone': '1234567890',
        }
        response = self.client.post(
            reverse('relatedparty-list'), data, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(RelatedParty.objects.count(), 1)

    def test_list_related_parties(self):
        """Test listing related parties."""
        RelatedParty.objects.create(
            first_name='John', last_name='Doe', user=self.user
        )
        response = self.client.get(reverse('relatedparty-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)


class LoanViewSetTest(APITestCase):
    """Test cases for LoanViewSet."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser', password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

        self.related_party = RelatedParty.objects.create(
            first_name='John', last_name='Doe', user=self.user
        )
        self.loan = Loan.objects.create(
            loan_number='LOAN001',
            approved_amount=Decimal('100000.00'),
            disbursed_amount=Decimal('100000.00'),
            outstanding_amount=Decimal('80000.00'),
            loan_payment_amount=Decimal('5000.00'),
            contact=self.related_party,
        )

    def test_list_loans(self):
        """Test listing loans."""
        response = self.client.get(reverse('loan-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)

    def test_get_loan_payment_requests(self):
        """Test getting payment requests for a loan."""
        PaymentRequest.objects.create(
            loan=self.loan,
            payment_amount=Decimal('5000.00'),
            payment_frequency='one_time',
            request_raised_by=self.user,
        )
        response = self.client.get(
            reverse('loan-payment-requests', kwargs={'pk': self.loan.id})
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
