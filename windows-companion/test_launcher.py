import importlib.util
import json
import sys
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).with_name("launcher.py")
spec = importlib.util.spec_from_file_location("authsphere_launcher", MODULE_PATH)
launcher = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = launcher
spec.loader.exec_module(launcher)

CODE = "A" * 43


def write_config(tmp_path, pbix_path, authsphere_url="https://authsphere.example"):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({
        "authsphere_url": authsphere_url,
        "pbix_path": str(pbix_path),
    }), encoding="utf-8")
    return config_path


def test_custom_link_accepts_only_fixed_launch_action():
    assert launcher.parse_launch_uri(f"authsphere://launch?code={CODE}") == CODE
    for uri in (
        f"authsphere://other?code={CODE}",
        f"authsphere://launch?code={CODE}&path=C%3A%5Cother.pbix",
        "authsphere://launch?code=short",
        f"https://launch?code={CODE}",
    ):
        with pytest.raises(launcher.LaunchError):
            launcher.parse_launch_uri(uri)


def test_config_requires_https_and_existing_predefined_pbix(tmp_path):
    pbix = tmp_path / "report.pbix"
    pbix.write_bytes(b"local test fixture")
    config = write_config(tmp_path, pbix)
    assert launcher.read_config(config) == ("https://authsphere.example", pbix)

    insecure = write_config(tmp_path, pbix, "http://authsphere.example")
    with pytest.raises(launcher.LaunchError, match="HTTPS"):
        launcher.read_config(insecure)

    missing = write_config(tmp_path, tmp_path / "missing.pbix")
    with pytest.raises(launcher.LaunchError, match="not found"):
        launcher.read_config(missing)


def test_launch_redeems_code_and_passes_only_configured_pbix(tmp_path, monkeypatch):
    pbix = tmp_path / "report.pbix"
    pbix.write_bytes(b"local test fixture")
    config = write_config(tmp_path, pbix)
    executable = tmp_path / "PBIDesktop.exe"
    calls = []
    monkeypatch.setattr(launcher, "redeem_code", lambda base, code: calls.append(("redeem", base, code)))
    monkeypatch.setattr(launcher, "find_powerbi_desktop", lambda: executable)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda args, **kwargs: calls.append(("open", args, kwargs)))

    launcher.launch(f"authsphere://launch?code={CODE}", config)

    assert calls[0] == ("redeem", "https://authsphere.example", CODE)
    assert calls[1][0] == "open"
    assert calls[1][1] == [str(executable), str(pbix)]
    assert calls[1][2]["shell"] is False


def test_missing_powerbi_desktop_reports_clear_error(tmp_path, monkeypatch):
    class MissingRegistry:
        HKEY_LOCAL_MACHINE = object()

        @staticmethod
        def OpenKey(_root, _key):
            raise OSError("not installed")

    monkeypatch.setitem(sys.modules, "winreg", MissingRegistry)
    monkeypatch.setattr(launcher.os, "name", "nt")
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "Program Files"))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "Program Files (x86)"))

    with pytest.raises(launcher.LaunchError, match="Power BI Desktop was not found"):
        launcher.find_powerbi_desktop()
