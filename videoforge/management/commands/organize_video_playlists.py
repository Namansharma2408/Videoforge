from os.path import relpath
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from videoforge.dashboard.collections import playlist_groups
from videoforge.dashboard.library import data_root, library


class Command(BaseCommand):
    help = "Organize rendered video packages under output/playlists."

    def handle(self, *args, **options):
        root = data_root()
        destination = root / "output" / "playlists"
        if destination.is_symlink():
            raise CommandError(f"{destination} must be a real directory.")
        links = {}
        for playlist, videos in playlist_groups(library()).items():
            if playlist == "added":
                continue
            for key in videos:
                path = Path(key)
                relative = path.parent
                if path.parts[1] == "uploading" and len(path.parts) > 3:
                    relative = Path(*path.parts[:3])
                if path.parts[1] == "striver_150_series":
                    name = path.parts[2]
                elif playlist == "long-form" and path.parts[1] == "uploading":
                    name = f"course_{relative.name}"
                else:
                    name = relative.name
                if relative == Path("output"):
                    relative = path
                    name = path.name
                link = destination / playlist / name
                target = root / relative
                if link in links and links[link] != target:
                    raise CommandError(f"Two source folders would use {link}.")
                links[link] = target
        for link, target in links.items():
            if link.parent.is_symlink():
                raise CommandError(f"{link.parent} must be a real directory.")
            if link.is_symlink():
                if link.resolve() == target:
                    continue
                raise CommandError(f"{link} already links to another location.")
            if link.exists():
                raise CommandError(f"{link} already exists.")
        for link, target in links.items():
            if not link.is_symlink():
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(relpath(target, link.parent), target_is_directory=target.is_dir())
        self.stdout.write(f"Organized {len(links)} packages across {len({link.parent for link in links})} playlists.")
