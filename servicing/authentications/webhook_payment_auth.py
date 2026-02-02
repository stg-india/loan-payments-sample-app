import time

from rest_framework.authentication import BaseAuthentication

import hmac
import hashlib
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.exceptions import AuthenticationFailed


class HMACWebhookAuthentication(BaseAuthentication):

    def authenticate(self, request):
        received_signature = request.headers.get("X-Signature")
        timestamp = request.headers.get("X-Timestamp")
        if not timestamp:
            raise AuthenticationFailed("Missing timestamp")

        # 5-minute window
        if abs(time.time() - int(timestamp)) > 300:
            raise AuthenticationFailed("Request expired")

        payload = f"{timestamp}.".encode() + request.body

        expected_signature = hmac.new(
            settings.WEBHOOK_SECRET_KEY.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(received_signature, expected_signature):
            raise AuthenticationFailed("Invalid signature")

        # No user associated with webhooks
        return (None, None)