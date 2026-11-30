"""Client-side license key verification and protection."""

from __future__ import annotations

import functools
import getpass
import hashlib
import json
import os
import socket
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, TypeVar

from .env import find_env_file, load_env_file

F = TypeVar("F", bound=Callable[..., Any])

LOCK_FILENAME = ".license_lock.json"


class LicenseError(RuntimeError):
    """Raised when license verification fails and exit_on_error=False."""


def get_machine_id(project_dir: Path | None = None) -> str:
    root = (project_dir or Path.cwd()).resolve()
    raw = f"{socket.gethostname()}:{uuid.getnode()}:{root}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def get_current_user() -> str:
    return f"{getpass.getuser()}@{socket.gethostname()}"


def _compute_checksum(
    license_key: str,
    activation_id: str,
    machine_id: str,
    project_name: str,
) -> str:
    payload = f"{license_key}|{activation_id}|{machine_id}|{project_name}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _resolve_config(
    env_path: Path | None = None,
    api_url: str | None = None,
) -> tuple[Path, str, str]:
    resolved_env = env_path or find_env_file()
    project_dir = resolved_env.parent if resolved_env else Path.cwd().resolve()
    env_vars = load_env_file(resolved_env)

    license_key = (
        env_vars.get("LICENSE_KEY")
        if "LICENSE_KEY" in env_vars
        else os.environ.get("LICENSE_KEY", "")
    ).strip()

    resolved_url = (
        api_url
        or env_vars.get("LICENSE_API_URL")
        or env_vars.get("LICENSE_ROUTE")
        or env_vars.get("LICENSE_SERVER_URL")
        or os.environ.get("LICENSE_API_URL")
        or os.environ.get("LICENSE_ROUTE")
        or os.environ.get("LICENSE_SERVER_URL")
        or ""
    ).strip().rstrip("/")

    return project_dir, license_key, resolved_url


def _post_json(
    url: str,
    payload: dict[str, Any],
    timeout: int = 10,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=req_headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body) if body else {}
            return resp.status, data if isinstance(data, dict) else {"ok": False}
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw) if raw else {}
            return err.code, data if isinstance(data, dict) else {"error": raw}
        except json.JSONDecodeError:
            return err.code, {"ok": False, "error": raw or str(err)}
    except urllib.error.URLError as err:
        return 0, {"ok": False, "error": f"Cannot reach license backend ({url}): {err.reason}"}


def _fail(message: str, exit_on_error: bool) -> None:
    if exit_on_error:
        print(f"LICENSE ERROR: {message}", file=sys.stderr)
        raise SystemExit(1)
    raise LicenseError(message)


def _is_local_lock_valid(
    lock_path: Path,
    license_key: str,
    machine_id: str,
    project_name: str,
) -> dict[str, Any] | None:
    if not lock_path.is_file():
        return None
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if data.get("license_key") != license_key:
        return None
    if data.get("machine_id") != machine_id:
        return None
    if data.get("project_name") != project_name:
        return None

    expected = _compute_checksum(
        data.get("license_key", ""),
        data.get("activation_id", ""),
        data.get("machine_id", ""),
        data.get("project_name", ""),
    )
    if data.get("checksum") != expected:
        return None
    return data


def require_license(
    *,
    api_url: str | None = None,
    verify_endpoint: str = "/api/verify",
    project_name: str | None = None,
    current_user: str | None = None,
    env_path: Path | str | None = None,
    verify_once: bool = True,
    timeout: int = 10,
    exit_on_error: bool = True,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Verify that LICENSE_KEY is set in .env and activated with the backend.

    By default:
    - If LICENSE_KEY is missing or blank in .env, errors and closes the program.
    - Activates once against the separate backend project and caches a machine-bound
      lock file (.license_lock.json) so subsequent runs do not need to re-verify.
    """
    resolved_env = Path(env_path) if env_path else None
    project_dir, license_key, resolved_url = _resolve_config(resolved_env, api_url)

    if not license_key:
        _fail(
            "LICENSE_KEY is missing or blank in .env. Set LICENSE_KEY to run this project.",
            exit_on_error,
        )

    proj = project_name or project_dir.name
    user = current_user or get_current_user()
    machine_id = get_machine_id(project_dir)
    lock_path = project_dir / LOCK_FILENAME

    if verify_once:
        cached = _is_local_lock_valid(lock_path, license_key, machine_id, proj)
        if cached is not None:
            return cached

    if not resolved_url:
        _fail(
            "LICENSE_API_URL (or LICENSE_ROUTE) is not configured in .env or arguments.",
            exit_on_error,
        )

    endpoint = verify_endpoint if verify_endpoint.startswith("/") else f"/{verify_endpoint}"
    target_url = f"{resolved_url}{endpoint}"

    status, resp = _post_json(
        target_url,
        {
            "license_key": license_key,
            "project_name": proj,
            "current_user": user,
            "machine_id": machine_id,
        },
        timeout=timeout,
        headers=headers,
    )

    is_valid = status == 200 and bool(resp.get("valid", resp.get("ok", False)))
    if not is_valid:
        err_msg = resp.get("error") or resp.get("message") or f"Backend rejected license (HTTP {status})."
        _fail(str(err_msg), exit_on_error)

    activation_id = str(resp.get("activation_id") or uuid.uuid4())
    lock_data = {
        "license_key": license_key,
        "activation_id": activation_id,
        "project_name": proj,
        "current_user": user,
        "machine_id": machine_id,
        "checksum": _compute_checksum(license_key, activation_id, machine_id, proj),
        "backend_response": resp,
    }
    if verify_once:
        lock_path.write_text(json.dumps(lock_data, indent=2), encoding="utf-8")

    return lock_data


def deactivate_license(
    *,
    api_url: str | None = None,
    revoke_endpoint: str = "/api/revoke",
    project_name: str | None = None,
    env_path: Path | str | None = None,
    timeout: int = 10,
    force: bool = False,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Revoke this project's activation on the backend and remove .license_lock.json."""
    resolved_env = Path(env_path) if env_path else None
    project_dir, license_key, resolved_url = _resolve_config(resolved_env, api_url)
    lock_path = project_dir / LOCK_FILENAME

    lock_data: dict[str, Any] = {}
    if lock_path.is_file():
        try:
            lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            lock_data = {}

    key = license_key or lock_data.get("license_key", "")
    proj = project_name or lock_data.get("project_name") or project_dir.name
    machine_id = lock_data.get("machine_id") or get_machine_id(project_dir)
    activation_id = lock_data.get("activation_id")

    resp: dict[str, Any] = {"ok": True}
    if key and resolved_url:
        endpoint = revoke_endpoint if revoke_endpoint.startswith("/") else f"/{revoke_endpoint}"
        status, resp = _post_json(
            f"{resolved_url}{endpoint}",
            {
                "license_key": key,
                "activation_id": activation_id,
                "project_name": proj,
                "machine_id": machine_id,
            },
            timeout=timeout,
            headers=headers,
        )
        if status != 200 or not resp.get("ok", True):
            if not force:
                raise LicenseError(
                    resp.get("error") or f"Failed to revoke license on backend (HTTP {status})."
                )

    if lock_path.is_file():
        lock_path.unlink()

    return resp


def protect(
    *,
    api_url: str | None = None,
    verify_endpoint: str = "/api/verify",
    project_name: str | None = None,
    verify_once: bool = True,
) -> Callable[[F], F]:
    """Decorator that enforces require_license() before running the target function."""

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            require_license(
                api_url=api_url,
                verify_endpoint=verify_endpoint,
                project_name=project_name,
                verify_once=verify_once,
            )
            return func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator
