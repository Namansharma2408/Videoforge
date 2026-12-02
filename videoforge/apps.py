from django.apps import AppConfig
class VideoForgeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "videoforge"

    def ready(self):
        from django.db.backends.signals import connection_created
        def enable_sqlite_pragmas(sender, connection, **kwargs):
            if connection.vendor == "sqlite":
                with connection.cursor() as cursor:
                    cursor.execute("PRAGMA journal_mode=WAL;")
                    cursor.execute("PRAGMA synchronous=NORMAL;")
                    cursor.execute("PRAGMA busy_timeout=30000;")
        connection_created.connect(enable_sqlite_pragmas, dispatch_uid="videoforge.sqlite_pragmas")
