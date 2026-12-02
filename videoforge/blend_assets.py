"""CLI commands for online Blender asset sources: `python main.py blendkit` and `python main.py blendswap`.

Both are read-only pipelines: search the public catalogs, download chosen
assets into VideoForge's `data/` cache, and record source/licence metadata in
a local index so renders can attribute assets correctly.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from engine.assets import blendkit as bk
from engine.assets import blendswap as bs

console = Console()
DATA_DIR = Path("data")
ADDON_DIR_DEFAULT = Path(os.environ.get("BLENDKIT_ADDON_DIR", "~/CodeFiles/Blendkit"))


def _json(value) -> None:
    console.print_json(json.dumps(value, indent=2, default=str))


def _mask(key: str) -> str:
    return f"{key[:8]}…{key[-4:]}" if len(key) > 14 else "set"


def _bytes(num: Optional[int]) -> str:
    if not num:
        return "—"
    for unit in ("B", "KiB", "MiB", "GiB"):
        if num < 1024:
            return f"{num:.1f}{unit}" if unit != "B" else f"{num}{unit}"
        num = float(num) / 1024
    return f"{num:.1f}TiB"


# ===================================================================== blendkit
blendkit_app = typer.Typer(help="Blendkit online asset library (search + download)", no_args_is_help=True)


@blendkit_app.command("status")
def blendkit_status():
    """Show add-on source, client binary, running client and cache state."""
    addon_dir = ADDON_DIR_DEFAULT.expanduser()
    binary = bk.client_binary_path(DATA_DIR)
    running = bk.find_running_client()
    stats = bk.cache_stats(DATA_DIR)
    checks = [
        ("Addon source", addon_dir.joinpath("blender_manifest.toml").exists(), str(addon_dir)),
        ("Client binary", binary is not None, str(binary) if binary else "run `python main.py blendkit setup`"),
        ("Client running", running is not None,
         f"port {running}" if running else "starts on demand with search/download"),
        ("Cached assets", stats["assets"] > 0, f"{stats['assets']} files, {_bytes(stats['bytes'])} in {stats['root']}"),
    ]
    table = Table("Check", "Status", "Detail")
    for name, ok, detail in checks:
        table.add_row(name, "[green]OK[/green]" if ok else "[yellow]—[/yellow]", detail)
    console.print(table)


@blendkit_app.command("setup")
def blendkit_setup(
    addon_dir: Path = typer.Option(ADDON_DIR_DEFAULT, "--addon-dir", help="Blendkit add-on source checkout"),
    zip_path: Optional[Path] = typer.Option(None, "--zip", help="Use a local release zip instead of downloading"),
    skip_addon: bool = typer.Option(False, "--skip-addon", help="Do not build/install the Blender add-on"),
):
    """Install the client binary (and optionally the add-on into Blender), then start the client."""
    try:
        bundle = zip_path or bk.fetch_release_zip(DATA_DIR)
        console.print(f"[cyan]Release zip:[/cyan] {bundle}")
        binary = bk.install_client_binary(DATA_DIR, bundle)
        console.print(f"[green]Client binary installed:[/green] {binary}")
        if not skip_addon:
            addon_zip = bk.install_addon_into_blender(addon_dir.expanduser(), DATA_DIR)
            console.print(f"[green]Add-on installed into Blender:[/green] {addon_zip.name}")
        if bk.find_running_client() is None:
            bk.start_client(binary)
            console.print(f"[green]Client started[/green] on port {bk.CLIENT_PORTS[0]}")
        else:
            console.print("[green]Client already running[/green]")
    except bk.BlendKitError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)


@blendkit_app.command("search")
def blendkit_search(
    query: str,
    asset_type: str = typer.Option("model", "--type", help="model, material, hdr, scene, brush, nodegroup, printable"),
    category: str = typer.Option("", "--category"),
    free_first: bool = typer.Option(False, "--free-first", help="Order free assets first"),
    limit: int = typer.Option(12, "--limit", min=1, max=72),
    as_json: bool = typer.Option(False, "--json"),
):
    """Search blendkit.com and remember results for `python main.py blendkit download N`."""
    try:
        client = bk.ensure_client(DATA_DIR)
        results, _next = client.search(query, asset_type=asset_type, category=category,
                                       free_first=free_first, page_size=limit)
    except bk.BlendKitError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)
    store = bk.cache_root(DATA_DIR) / "last_search.json"
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps({"query": query, "asset_type": asset_type, "results": results}),
                     encoding="utf-8")
    if as_json:
        _json([bk.summarize_asset(a) for a in results])
        return
    table = Table("#", "Name", "Type", "Licence", "Author", "Size", "Base ID")
    for i, asset in enumerate(results):
        info = bk.summarize_asset(asset)
        table.add_row(str(i), info["name"][:44], info["asset_type"], str(info["license"]),
                      str(info["author"])[:18], _bytes(info["size_bytes"]), info["base_id"][:8])
    console.print(table)
    console.print("[dim]Download with: python main.py blendkit download <#>[/dim]")


@blendkit_app.command("download")
def blendkit_download(
    reference: str = typer.Argument(..., help="Index from the last search, or an asset_base_id"),
    timeout: float = typer.Option(900.0, "--timeout"),
):
    """Download one Blendkit asset into data/blendkit/assets and index it."""
    asset = _resolve_blendkit_asset(reference)
    if asset is None:
        console.print(f"[red]Unknown asset reference {reference!r}. Run `python main.py blendkit search` first "
                      f"or pass an asset_base_id.[/red]")
        raise typer.Exit(20)
    try:
        client = bk.ensure_client(DATA_DIR)
        with console.status(f"Downloading {asset.get('name', 'asset')}…"):
            entry = bk.download_to_cache(client, asset, DATA_DIR, timeout=timeout)
    except bk.BlendKitError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)
    console.print(f"[green]Downloaded:[/green] {entry['file']} ({_bytes(entry['size_bytes'])})")
    console.print(f"[dim]Licence: {entry['license']} — {entry['source_url']}[/dim]")


def _resolve_blendkit_asset(reference: str) -> Optional[dict]:
    if reference.isdigit():
        store = bk.cache_root(DATA_DIR) / "last_search.json"
        if store.exists():
            results = json.loads(store.read_text(encoding="utf-8")).get("results", [])
            if int(reference) < len(results):
                return results[int(reference)]
        return None
    client = bk.BlendKitClient()
    results, _ = client.search(f"asset_base_id:{reference}", page_size=3, timeout=60)
    return results[0] if results else None


@blendkit_app.command("list")
def blendkit_list():
    """List downloaded Blendkit assets from the local index."""
    entries = bk.read_index(DATA_DIR)
    if not entries:
        console.print("[yellow]No Blendkit assets downloaded yet.[/yellow]")
        return
    table = Table("Name", "Type", "Licence", "Size", "File")
    for entry in entries:
        table.add_row(entry.get("name", "")[:44], entry.get("asset_type", ""),
                      str(entry.get("license", "")), _bytes(entry.get("size_bytes")),
                      entry.get("file", ""))
    console.print(table)


@blendkit_app.command("stop")
def blendkit_stop():
    """Ask the local Blendkit-Client to shut down."""
    port = bk.find_running_client()
    if port is None:
        console.print("[yellow]No running client found.[/yellow]")
        return
    bk.BlendKitClient(port=port).shutdown()
    console.print(f"[green]Shutdown requested[/green] on port {port}")


# =================================================================== blendswap
blendswap_app = typer.Typer(help="BlendSwap catalog via its REST API (search + download)", no_args_is_help=True)


def _client(key: Optional[str]) -> bs.BlendSwapClient:
    try:
        return bs.BlendSwapClient(key=key)
    except bs.BlendSwapError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)


@blendswap_app.command("status")
def blendswap_status(key: Optional[str] = typer.Option(None, "--key", envvar="BLENDSWAP_API_KEY")):
    """Check the API key, credit balance, free downloads and cache state."""
    client = _client(key)
    try:
        account = client.me()
    except bs.BlendSwapError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)
    stats = bs.cache_stats(DATA_DIR)
    table = Table("Check", "Detail")
    table.add_row("API key", _mask(client.key))
    table.add_row("Credits remaining", str(account.get("credits", "—")))
    table.add_row("Free downloads left today", str(account.get("api_free_downloads_remaining_today", "—")))
    table.add_row("Daily download allowance", str(account.get("api_download_cap", bs.FREE_DOWNLOADS_PER_DAY)))
    table.add_row("Cached assets", f"{stats['assets']} files, {_bytes(stats['bytes'])} in {stats['root']}")
    console.print(table)


@blendswap_app.command("search")
def blendswap_search(
    query: str = typer.Argument(""),
    asset_type: str = typer.Option("", "--type", help="model_3d, material, hdri, simulation, tool, theme, addon"),
    license_key: str = typer.Option("", "--license", help="cc0, cc_by, cc_by_sa, …"),
    category: str = typer.Option("", "--category"),
    sort: str = typer.Option("newest", "--sort", help="newest, downloads, likes"),
    page: int = typer.Option(1, "--page", min=1),
    per_page: int = typer.Option(25, "--per-page", min=1, max=100),
    as_json: bool = typer.Option(False, "--json"),
):
    """Search the BlendSwap catalog (free, does not spend credits)."""
    client = _client(key=None)
    try:
        envelope = client.search(q=query, asset_type=asset_type, license_key=license_key,
                                 category=category, sort=sort, page=page, per_page=per_page)
    except bs.BlendSwapError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)
    rows = [bs.summarize_asset(a) for a in envelope.get("data", [])]
    store = bs.cache_root(DATA_DIR) / "last_search.json"
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps(envelope), encoding="utf-8")
    if as_json:
        _json(rows)
        return
    table = Table("ID", "Title", "Type", "Licence", "Author", "Size", "Blender")
    for row in rows:
        table.add_row(str(row["asset_id"]), row["name"][:44], str(row["asset_type"]),
                      str(row["license"]), str(row["author"])[:18],
                      _bytes(row["size_bytes"]), ",".join(row["blender_versions"]))
    console.print(table)
    pagination = envelope.get("pagination") or {}
    if pagination.get("pages", 1) > pagination.get("page", 1):
        console.print(f"[dim]Page {pagination.get('page')} of {pagination.get('pages')} "
                      f"— continue with --page {pagination.get('page', 1) + 1}[/dim]")


@blendswap_app.command("show")
def blendswap_show(asset_id: int):
    """Full metadata for one BlendSwap asset (free)."""
    client = _client(key=None)
    try:
        asset = client.get_asset(asset_id)
    except bs.BlendSwapError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)
    _json(bs.summarize_asset(asset) | {
        "description": (asset.get("description") or "")[:600],
        "tags": asset.get("tags"),
        "files": asset.get("files"),
        "license_url": (asset.get("license") or {}).get("url"),
    })


@blendswap_app.command("download")
def blendswap_download(
    asset_id: int,
    file_id: Optional[int] = typer.Option(None, "--file-id"),
    yes: bool = typer.Option(False, "--yes", help="Do not ask before credit-charged downloads"),
):
    """Download one asset file (free allowance first, then 10 credits)."""
    client = _client(key=None)
    try:
        account = client.me()
        free_left = int(account.get("api_free_downloads_remaining_today")
                        or account.get("free_downloads_left") or 0)
        if free_left <= 0 and not yes:
            credits = int(account.get("credits") or 0)
            if not typer.confirm(
                    f"Free daily downloads are used up. This will cost {bs.CREDITS_PER_DOWNLOAD} credits "
                    f"(balance: {credits}). Continue?"):
                raise typer.Abort()
        entry = bs.download_to_cache(client, asset_id, DATA_DIR, file_id=file_id)
    except bs.BlendSwapError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(60)
    console.print(f"[green]Downloaded:[/green] {entry['file']} ({_bytes(entry['size_bytes'])})")
    cost = "free allowance" if entry["reason"] == "free_allowance" else (
        "free (repeat within 24h)" if entry["reason"] == "repeat" else
        f"{entry['credits_spent']} credits")
    console.print(f"[dim]Cost: {cost} — licence: {entry['license']} (uploader-declared) — {entry['source_url']}[/dim]")


@blendswap_app.command("list")
def blendswap_list():
    """List downloaded BlendSwap assets from the local index."""
    entries = bs.read_index(DATA_DIR)
    if not entries:
        console.print("[yellow]No BlendSwap assets downloaded yet.[/yellow]")
        return
    table = Table("Name", "Licence", "Cost", "Size", "File")
    for entry in entries:
        table.add_row(entry.get("name", "")[:44], str(entry.get("license", "")),
                      str(entry.get("credits_spent", 0)) + " cr" if entry.get("charged") else "free",
                      _bytes(entry.get("size_bytes")), entry.get("file", ""))
    console.print(table)
