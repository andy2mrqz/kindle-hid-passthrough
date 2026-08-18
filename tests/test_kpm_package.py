import json
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KPM = ROOT / "kpm"


def test_manifests_agree_on_version_and_platforms():
    pkg = json.loads((KPM / "manifest.json").read_text())
    repo = json.loads((KPM / "repo.json").read_text())
    artifact = repo["packages"][pkg["id"]]["artifacts"][0]

    assert artifact["version"] == pkg["version"]
    assert artifact["supported_platforms"] == pkg["supported_platforms"]
    assert set(pkg["supported_platforms"]) <= {"kindle", "kindle5", "kindlepw2", "kindlehf"}
    assert ":" in artifact["url"]


def test_package_version_matches_config():
    pkg = json.loads((KPM / "manifest.json").read_text())
    config = (ROOT / "kindle_hid_passthrough" / "config.py").read_text()
    version = [int(p) for p in config.split('__version__ = "')[1].split('"')[0].split(".")]
    assert pkg["version"] == version


def _run_hook(tmp_path, hook, *args):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "install.sh").write_text('#!/bin/sh\necho "$(cd "$(dirname "$0")/.." && pwd) $1"\n')
    (tmp_path / hook).write_bytes((KPM / hook).read_bytes())
    return subprocess.run(
        ["sh", hook, *args], cwd=tmp_path, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_install_hook_calls_installer_from_package_root(tmp_path):
    assert _run_hook(tmp_path, "install.sh") == f"{tmp_path} installAll"


def test_uninstall_hook_uninstalls(tmp_path):
    assert _run_hook(tmp_path, "uninstall.sh") == f"{tmp_path} uninstallAll"


def test_uninstall_hook_is_a_noop_on_upgrade(tmp_path):
    assert _run_hook(tmp_path, "uninstall.sh", "upgrade") == ""


def test_kpkg_manifest_is_at_an_archive_path_kpm_accepts(tmp_path):
    payload = tmp_path / "output"
    payload.mkdir()
    for name in ("manifest.json", "install.sh", "uninstall.sh"):
        (payload / name).write_bytes((KPM / name).read_bytes())
    kpkg = tmp_path / "test.kpkg"
    subprocess.run(["tar", "-czf", kpkg, "-C", payload, "."], check=True)

    with tarfile.open(kpkg) as tar:
        names = tar.getnames()
    assert {"manifest.json", "/manifest.json", "./manifest.json"} & set(names)
    assert not {"rootfs", "./rootfs", "startup.sh", "./startup.sh"} & set(names)
