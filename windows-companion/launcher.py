"""Fixed-action Windows companion for AuthSphere's local Power BI dashboard."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AuthSphere"
CONFIG_PATH = APP_DIR / "config.json"
CODE_PATTERN = re.compile(r"[A-Za-z0-9_-]{40,50}\Z")


class LaunchError(Exception):
    """A safe, user-readable failure message."""


def read_config(path: Path = CONFIG_PATH) -> tuple[str, Path]:
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        base_url = config["authsphere_url"].rstrip("/")
        pbix_path = Path(config["pbix_path"]).expanduser()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise LaunchError(f"Launcher configuration is missing or invalid: {path}") from exc

    parsed = urlsplit(base_url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.path not in ("", "/"):
        raise LaunchError("authsphere_url must be the HTTPS base address of your AuthSphere app.")
    if not pbix_path.is_absolute() or pbix_path.suffix.lower() != ".pbix":
        raise LaunchError("pbix_path must be an absolute path to your .pbix file.")
    if not pbix_path.is_file():
        raise LaunchError(f"The configured PBIX file was not found: {pbix_path}")
    return base_url, pbix_path


def parse_launch_uri(uri: str) -> str:
    try:
        parsed = urlsplit(uri)
        query = parse_qs(parsed.query, strict_parsing=True)
    except ValueError as exc:
        raise LaunchError("The AuthSphere launch link is invalid.") from exc
    code_values = query.get("code", [])
    if (parsed.scheme != "authsphere" or parsed.netloc != "launch" or parsed.path
            or parsed.fragment or set(query) != {"code"} or len(code_values) != 1
            or not CODE_PATTERN.fullmatch(code_values[0])):
        raise LaunchError("The AuthSphere launch link is invalid or expired.")
    return code_values[0]


def redeem_code(base_url: str, code: str) -> None:
    body = json.dumps({"code": code}).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/api/powerbi/redeem",
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise LaunchError("This launch request has expired or was already used. Return to AuthSphere and try again.") from exc
        raise LaunchError(f"AuthSphere could not approve this launch (HTTP {exc.code}).") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise LaunchError("Could not reach AuthSphere securely. Check your internet connection and try again.") from exc
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise LaunchError("AuthSphere did not approve this launch request.")


def find_powerbi_desktop() -> Path:
    if os.name != "nt":
        raise LaunchError("The Power BI companion runs on Windows only.")

    import winreg

    registry_locations = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\PBIDesktop.exe"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\PBIDesktop.exe"),
    )
    for root, key_name in registry_locations:
        try:
            with winreg.OpenKey(root, key_name) as key:
                executable = Path(winreg.QueryValue(key, None))
            if executable.is_file():
                return executable
        except (OSError, TypeError):
            continue

    program_files = [os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")]
    for folder in filter(None, program_files):
        executable = Path(folder) / "Microsoft Power BI Desktop" / "bin" / "PBIDesktop.exe"
        if executable.is_file():
            return executable
    raise LaunchError("Power BI Desktop was not found. Install it, then try again.")


def launch(uri: str, config_path: Path = CONFIG_PATH) -> None:
    code = parse_launch_uri(uri)
    base_url, pbix_path = read_config(config_path)
    redeem_code(base_url, code)
    executable = find_powerbi_desktop()
    try:
        subprocess.Popen([str(executable), str(pbix_path)], shell=False, close_fds=True)
    except OSError as exc:
        raise LaunchError("Power BI Desktop could not be started. Check the installation and try again.") from exc


def show_error(message: str) -> None:
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "AuthSphere Power BI Launcher", 0x10)
    else:
        print(message, file=sys.stderr)


def main(args: list[str] | None = None) -> int:
    args = sys.argv[1:] if args is None else args
    if len(args) != 1:
        show_error("This launcher accepts only an AuthSphere launch link.")
        return 2
    try:
        launch(args[0])
    except LaunchError as exc:
        show_error(str(exc))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
