from django.apps import AppConfig


class ServicingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'servicing'

    def ready(self):
        """
        Import audit signals when app is ready.
        """
        from . import audit_signals  # noqa
