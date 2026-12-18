from django.test.runner import DiscoverRunner

import testing_postgres


class EphemeralPostgresDiscoverRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        testing_postgres.start_ephemeral_postgres_if_needed()
        testing_postgres.configure_django_database_from_ephemeral()
        return super().setup_databases(**kwargs)