
from datetime import datetime, timedelta
from os.path import join
import os
import shutil

from django.conf import settings


class RequestLogMiddleware:
    """Request Logging Middleware."""

    def __init__(self, get_response):
        self.get_response = get_response
        pass

    def __call__(self, request):
        """
        Creating log file daily

        Args:
            request (http): put response

        Returns:
            response
        """
        response = self.get_response(request)

        #
        prev_date = str(datetime.now().date() - (timedelta(days=1)))
        if prev_date not in os.listdir(settings.LOG_DIR):
            os.mkdir(join(settings.LOG_DIR, prev_date))
            curdir = join(settings.LOG_DIR, prev_date)

            copy_to_path = join(curdir, "sync_debug.log")
            aysnc_copy_to_path = join(curdir, "async_debug.log")

            shutil.copyfile(settings.SYNC_LOG_FILE_PATH, copy_to_path)
            shutil.copyfile(settings.ASYNC_FILE_PATH, aysnc_copy_to_path)

            log_file = open(settings.SYNC_LOG_FILE_PATH, "r+")
            log_file.truncate(0)
            log_file.close()

            log_file_async = open(settings.ASYNC_FILE_PATH, "r+")
            log_file_async.truncate(0)
            log_file_async.close()

        return response

    def process_exception(self, request, exception):
        pass


