from django.apps import AppConfig


class CustomerAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'customer_app'

    def ready(self):
        # Seed default materials/units/pricing once at startup if empty
        try:
            from .models import MaterialPricing
            MaterialPricing.seed_defaults()
        except Exception:
            # Avoid crashing app startup (e.g., during migrations)
            pass