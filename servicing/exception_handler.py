"""
Custom exception handler for DRF responses.
"""

from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
import logging

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Custom exception handler that provides better error responses
    and logs exceptions for debugging.
    """
    response = exception_handler(exc, context)

    if response is not None:
        # Log the exception
        logger.warning(
            f"Exception in {context['view'].__class__.__name__}: {str(exc)}"
        )

        # Customize response format
        if isinstance(response.data, dict):
            customized_response = {
                'status': 'error',
                'message': 'An error occurred while processing your request.',
                'details': response.data,
            }
            return Response(customized_response, status=response.status_code)

    return response
