"""Download, verify and install third-party look assets per-user.

Every remote asset is pinned in data/manifest.json with a sha256 checksum.
Downloads are cached in ~/.cache/deskmorph so later switches work offline.
"""

from __future__ import annotations

import hashlib
import io
import json
import lzma
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import paths

Progress = Callable[[str], None]
USER_AGENT = "DeskMorph/0.1 (+https://github.com/Tahrik-OSS/deskmorph)"


class AssetError(RuntimeError):
    pass


@dataclass
class Asset:
    id: str
    title: str
    format: str
    install: list[dict]
    provides: list[str]
    url: str | None = None
    sha256: str | None = None
    mirrors: list[str] = field(default_factory=list)
    strip: int = 0
    license: str = ""
    homepage: str = ""


def load_manifest(data_dir: Path | None = None) -> dict[str, Asset]:
    data_dir = data_dir or paths.app_data_dir()
    raw = json.loads((data_dir / "manifest.json").read_text())
    assets = {}
    for aid, spec in raw["assets"].items():
        assets[aid] = Asset(
            id=aid,
            title=spec.get("title", aid),
            format=spec["format"],
            install=spec["install"],
            provides=spec["provides"],
            url=spec.get("url"),
            sha256=spec.get("sha256"),
            mirrors=spec.get("mirrors", []),
            strip=spec.get("strip", 0),
            license=spec.get("license", ""),
            homepage=spec.get("homepage", ""),
        )
    return assets


def target_root(name: str) -> Path:
    return {
        "themes": paths.themes_dir(),
        "icons": paths.icons_dir(),
        "sounds": paths.sounds_dir(),
        "fonts": paths.fonts_dir(),
        "backgrounds": paths.backgrounds_dir(),
        "state": paths.state_dir(),
    }[name]


def resolve_provided(rel: str) -> Path:
    root, _, rest = rel.partition("/")
    return target_root(root) / rest


def is_installed(asset: Asset) -> bool:
    return all(resolve_provided(p).exists() for p in asset.provides)


def is_cached(asset: Asset) -> bool:
    if asset.format == "bundled":
        return True
    f = cache_file(asset)
    return f.is_file() and sha256_file(f) == asset.sha256


def cache_file(asset: Asset) -> Path:
    return paths.cache_dir() / "downloads" / f"{asset.id}-{(asset.sha256 or '')[:12]}"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- download

def fetch(asset: Asset, progress: Progress | None = None) -> Path:
    """Return a verified local copy of the asset, downloading if needed."""
    if asset.format == "bundled":
        raise AssetError("bundled assets have nothing to fetch")
    dest = cache_file(asset)
    if dest.is_file() and sha256_file(dest) == asset.sha256:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    errors = []
    for url in [asset.url, *asset.mirrors]:
        if not url:
            continue
        if progress:
            progress(f"Downloading {asset.title}…")
        tmp = dest.with_suffix(".part")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as out:
                shutil.copyfileobj(resp, out, 1 << 20)
        except OSError as exc:
            errors.append(f"{url}: {exc}")
            tmp.unlink(missing_ok=True)
            continue
        got = sha256_file(tmp)
        if got != asset.sha256:
            tmp.unlink(missing_ok=True)
            errors.append(f"{url}: checksum mismatch (got {got})")
            continue
        tmp.replace(dest)
        return dest
    raise AssetError(f"Could not download {asset.title}:\n" + "\n".join(errors))


# ---------------------------------------------------------------- unpack

def _safe_members(tar: tarfile.TarFile, strip: int):
    for m in tar.getmembers():
        parts = Path(m.name).parts[strip:]
        if not parts:
            continue
        name = Path(*parts)
        if name.is_absolute() or ".." in name.parts:
            continue
        if m.isdev():
            continue
        m.name = str(name)
        yield m


def _extract_tar(fileobj, dest: Path, strip: int) -> None:
    with tarfile.open(fileobj=fileobj, mode="r:*") as tar:
        members = list(_safe_members(tar, strip))
        tar.extractall(dest, members=members, filter="tar")


def _read_ar(path: Path) -> dict[str, bytes]:
    """Minimal reader for the `ar` archives used by .deb packages."""
    data = path.read_bytes()
    if not data.startswith(b"!<arch>\n"):
        raise AssetError(f"{path.name} is not a .deb archive")
    pos, out = 8, {}
    while pos + 60 <= len(data):
        header = data[pos:pos + 60]
        name = header[:16].decode().strip().rstrip("/")
        size = int(header[48:58].decode().strip())
        pos += 60
        out[name] = data[pos:pos + size]
        pos += size + (size % 2)
    return out


def _extract_deb(path: Path, dest: Path) -> None:
    members = _read_ar(path)
    for name, payload in members.items():
        if name.startswith("data.tar"):
            if name.endswith(".xz"):
                payload = lzma.decompress(payload)
            elif name.endswith(".zst"):
                raise AssetError("zstd-compressed .deb is not supported")
            _extract_tar(io.BytesIO(payload), dest, 0)
            _relativize_symlinks(dest)
            return
    raise AssetError(f"{path.name} has no data archive")


def _relativize_symlinks(root: Path) -> None:
    """Debian packages may contain absolute symlinks (/usr/share/...).
    Point them inside the extracted tree so the copy is self-contained."""
    for link in root.rglob("*"):
        if link.is_symlink():
            target = os.readlink(link)
            if target.startswith("/"):
                new_target = root / target.lstrip("/")
                link.unlink()
                link.symlink_to(os.path.relpath(new_target, link.parent))


def unpack(asset: Asset, archive: Path, dest: Path) -> None:
    if asset.format in ("tar.gz", "tar.xz", "tar"):
        with open(archive, "rb") as fh:
            _extract_tar(fh, dest, asset.strip)
    elif asset.format == "deb":
        _extract_deb(archive, dest)
    elif asset.format == "file":
        pass  # used as-is
    else:
        raise AssetError(f"unknown format {asset.format}")


# ---------------------------------------------------------------- install

def _copy_tree(src: Path, dst: Path) -> None:
    if not src.exists():
        raise AssetError(f"missing in archive: {src}")
    tmp = dst.with_name(dst.name + ".deskmorph-new")
    if tmp.exists():
        shutil.rmtree(tmp)
    shutil.copytree(src, tmp, symlinks=True)
    if dst.exists() or dst.is_symlink():
        if dst.is_dir() and not dst.is_symlink():
            shutil.rmtree(dst)
        else:
            dst.unlink()
    tmp.rename(dst)


def _run_script(workdir: Path, script: str, args: list[str], progress: Progress | None) -> None:
    """Run an upstream install script into a private staging folder, then copy
    the result. Upstream scripts delete theme folders matching their name in
    the destination; staging keeps them away from the user's real folders."""
    stage_root = workdir / ".deskmorph-stage"
    staging = {
        "{themes}": (stage_root / "themes", paths.themes_dir()),
        "{icons}": (stage_root / "icons", paths.icons_dir()),
    }
    args = [str(staging[a][0]) if a in staging else a for a in args]
    for stage, _ in staging.values():
        stage.mkdir(parents=True, exist_ok=True)
    _exec_script(workdir, script, args, home=stage_root)
    # Scripts sometimes create absolute links into their destination; make
    # them relative so they survive the move out of staging.
    for link in stage_root.rglob("*"):
        if link.is_symlink():
            target = os.readlink(link)
            if target.startswith(str(stage_root)):
                link.unlink()
                link.symlink_to(os.path.relpath(target, link.parent))
    for stage, real in staging.values():
        real.mkdir(parents=True, exist_ok=True)
        for child in stage.iterdir():
            _copy_tree(child, real / child.name)
    shutil.rmtree(stage_root)


def _host_shell_version() -> str:
    from . import extensions

    return extensions.shell_version(extensions.ShellExtensions())


def _shell_shim(home: Path, version: Callable[[], str] = _host_shell_version) -> Path | None:
    """Upstream install scripts pick their GNOME Shell styles from `gnome-shell --version`.
    Inside a Flatpak there is no gnome-shell command, and the scripts then fall back to
    older styles. Provide a stand-in that reports the host's Shell version."""
    if shutil.which("gnome-shell"):
        return None
    bindir = home / ".deskmorph-bin"
    bindir.mkdir(parents=True, exist_ok=True)
    shim = bindir / "gnome-shell"
    shim.write_text(f'#!/bin/sh\necho "GNOME Shell {version()}"\n')
    shim.chmod(0o755)
    return bindir


def _exec_script(workdir: Path, script: str, args: list[str], home: Path) -> None:
    # HOME points into staging so nothing outside it can be touched.
    env = {**os.environ, "HOME": str(home), "SUDO_USER": ""}
    bindir = _shell_shim(home)
    if bindir:
        env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '/usr/bin:/bin')}"
    proc = subprocess.run(
        ["bash", script, *args],
        cwd=workdir,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise AssetError(
            f"{script} failed ({proc.returncode}):\n{proc.stderr[-2000:] or proc.stdout[-2000:]}"
        )


def install(asset: Asset, progress: Progress | None = None, data_dir: Path | None = None) -> None:
    data_dir = data_dir or paths.app_data_dir()
    if progress:
        progress(f"Installing {asset.title}…")
    with tempfile.TemporaryDirectory(prefix="deskmorph-") as tmpd:
        work = Path(tmpd)
        archive = None
        if asset.format != "bundled":
            archive = fetch(asset, progress)
            unpack(asset, archive, work)
        for step in asset.install:
            op = step["op"]
            if op == "copy_dir":
                src = work / step["from"]
                dst = target_root(step["to"]) / step["name"]
                dst.parent.mkdir(parents=True, exist_ok=True)
                _copy_tree(src, dst)
            elif op == "copy_bundled":
                src = data_dir / step["from"]
                root = target_root(step["to"])
                if step["name"] == ".":
                    # merge into a shared folder (e.g. backgrounds)
                    root.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(src, root, dirs_exist_ok=True)
                else:
                    # replace completely so files removed from the app disappear too
                    root.mkdir(parents=True, exist_ok=True)
                    _copy_tree(src, root / step["name"])
            elif op == "copy_file":
                dst = target_root(step["to"]) / step["name"]
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(archive, dst)
            elif op == "extract_inner_tar":
                root = target_root(step["to"])
                root.mkdir(parents=True, exist_ok=True)
                inner = work / step["from"]
                staging = work / ("_inner_" + inner.name)
                staging.mkdir()
                with open(inner, "rb") as fh:
                    _extract_tar(fh, staging, 0)
                for child in staging.iterdir():
                    _copy_tree(child, root / child.name)
            elif op == "run_script":
                _run_script(work, step["script"], step.get("args", []), progress)
            else:
                raise AssetError(f"unknown install op {op}")
    if any(s["to"] == "fonts" for s in asset.install if "to" in s):
        if shutil.which("fc-cache"):
            subprocess.run(["fc-cache", "-f", str(paths.fonts_dir())], check=False,
                           capture_output=True)


def ensure(asset_ids: list[str], progress: Progress | None = None,
           manifest: dict[str, Asset] | None = None, force: bool = False) -> None:
    manifest = manifest or load_manifest()
    for aid in asset_ids:
        asset = manifest[aid]
        # Bundled assets are cheap and change with app updates: always refresh.
        if force or asset.format == "bundled" or not is_installed(asset):
            install(asset, progress)


def fetch_all(progress: Progress | None = None, manifest: dict[str, Asset] | None = None) -> None:
    """Download every remote asset into the cache (offline mode)."""
    manifest = manifest or load_manifest()
    for asset in manifest.values():
        if asset.format != "bundled":
            fetch(asset, progress)
