from django.contrib import admin
from .models import RelatedParty, Loan, PaymentRequest, PaymentHistory, EmailOutbox
from .audit_models import AuditLog

@admin.register(RelatedParty)
class RelatedPartyAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'email', 'phone', 'user')
    search_fields = ('first_name', 'last_name', 'email', 'phone')
    list_filter = ('user',)

@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ('id', 'loan_number', 'approved_amount', 'disbursed_amount', 'outstanding_amount', 'loan_payment_amount', 'payment_due_date', 'contact')
    search_fields = ('loan_number',)
    list_filter = ('contact',)

@admin.register(PaymentRequest)
class PaymentRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'loan', 'payment_amount', 'status', 'payment_frequency', 'created', 'request_raised_by')
    search_fields = ('id', 'loan__loan_number')
    list_filter = ('status', 'payment_frequency', 'loan', 'request_raised_by')

@admin.register(PaymentHistory)
class PaymentHistoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'loan', 'payment_amount', 'processed_at', 'payment_request')
    search_fields = ('id', 'loan__loan_number')
    list_filter = ('loan', 'payment_request')


@admin.register(AuditLog)
class AuditLogsAdmin(admin.ModelAdmin):
    list_display = ('id', 'action', 'timestamp', 'user__username', 'old_values', 'new_values', 'user_agent', 'ip_address')
    search_fields = ('id', 'user__username', 'ip_address')
    list_filter = ('user__username', 'ip_address')

@admin.register(EmailOutbox)
class EmailOutboxAdmin(admin.ModelAdmin):
    list_display = ('id', 'email_type', 'related_party', 'payment_request', 'status', 'created_at', 'updated_at')
    search_fields = ('related_party__first_name', 'related_party__last_name', 'payment_request__id')
    list_filter = ('email_type', 'status')