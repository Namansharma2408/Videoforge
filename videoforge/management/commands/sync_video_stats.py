from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from dotenv import load_dotenv

from videoforge.dashboard.media_stats import sync_platform
from videoforge.models import PublishedVideo, UploadJob


class Command(BaseCommand):
    help = "Fetch current video lists and view counts from YouTube and Instagram."

    def add_arguments(self, parser):
        parser.add_argument("platform", nargs="?", choices=UploadJob.Platform.values)
        parser.add_argument("--authorize-youtube", action="store_true")

    def handle(self, *args, **options):
        load_dotenv(settings.BASE_DIR / ".env")
        platforms = [options["platform"]] if options["platform"] else UploadJob.Platform.values
        errors = []
        for platform in platforms:
            sync = sync_platform(platform, force=True, authorize=options["authorize_youtube"])
            if sync is None:
                self.stdout.write(f"{platform}: verification already running.")
            elif sync.error:
                errors.append(f"{platform}: {sync.error}")
            else:
                count = PublishedVideo.objects.filter(platform=platform).count()
                self.stdout.write(f"{platform}: verified {count} published videos.")
        if errors:
            raise CommandError("\n".join(errors))
