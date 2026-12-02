from threading import Event

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.management.commands.runserver import Command as Runserver
from dotenv import load_dotenv


class Command(Runserver):
    help = "Run the local upload dashboard and its YouTube and Instagram workers."

    def handle(self, *args, **options):
        address = options["addrport"] or ""
        host, separator, _ = address.rpartition(":")
        if separator and host not in {"localhost", "127.0.0.1", "[::1]"}:
            raise CommandError("The upload dashboard must listen on a loopback address.")
        load_dotenv(settings.BASE_DIR / ".env")
        settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        call_command("migrate", interactive=False, verbosity=options["verbosity"])
        self.stop_workers = Event()
        options["use_reloader"] = False
        try:
            super().handle(*args, **options)
        finally:
            self.stop_workers.set()

    def on_bind(self, server_port):
        from videoforge.dashboard.media_stats import start_stats_workers
        from videoforge.dashboard.queue import start_workers

        super().on_bind(server_port)
        start_workers(self.stop_workers)
        start_stats_workers(self.stop_workers)
