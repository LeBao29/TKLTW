"""Keep the standalone Bảo preview out of the main app test suite."""
from django.test.runner import DiscoverRunner

class IntegrationDiscoverRunner(DiscoverRunner):
    def build_suite(self, test_labels=None, **kwargs):
        return super().build_suite(test_labels or ["apps"], **kwargs)
