from __future__ import annotations

import ipaddress
import re
import socket
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse


ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".jfif", ".bmp", ".gif"}
MAX_LOGO_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


class SecurityValidationError(ValueError):
    """Raised when URL, path, or upload validation fails."""


def _is_blocked_ip(ip_str: str) -> bool:
    """Return True if IP is private, loopback, link-local, multicast, or reserved."""
    ip_obj = ipaddress.ip_address(ip_str)
    return bool(
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_external_url(url: str, *, resolve_dns: bool = True) -> str:
    """Validate an external HTTP/HTTPS URL and block SSRF targets."""
    raw = (url or "").strip()
    if not raw:
        raise SecurityValidationError("URL cannot be empty.")

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise SecurityValidationError("Only http and https URLs are supported.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise SecurityValidationError("URL must contain a valid hostname.")

    if hostname in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or hostname.endswith(".local"):
        raise SecurityValidationError("Local and internal hostnames are blocked for security.")

    # Direct IP literal check
    parsed_ip = None
    try:
        ipaddress.ip_address(hostname)
        parsed_ip = hostname
    except ValueError:
        parsed_ip = None

    if parsed_ip and _is_blocked_ip(parsed_ip):
        raise SecurityValidationError("Private or reserved IP addresses are blocked.")

    if resolve_dns:
        try:
            addr_infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        except socket.gaierror as exc:
            raise SecurityValidationError(f"Could not resolve hostname '{hostname}': {exc}") from exc

        if not addr_infos:
            raise SecurityValidationError(f"Hostname '{hostname}' did not resolve to any IP address.")

        for info in addr_infos:
            resolved_ip = info[4][0]
            # Strip IPv6 scope ID if present
            resolved_ip = resolved_ip.split("%")[0]
            if _is_blocked_ip(resolved_ip):
                raise SecurityValidationError(
                    f"Resolved IP address {resolved_ip} for '{hostname}' is in a restricted network range."
                )

    return raw


def sanitize_folder_segment(name: str, fallback: str = "Item") -> str:
    """Sanitize a project or folder name into a safe Windows-compatible directory name."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", (name or "").strip())
    cleaned = re.sub(r"\s+", "_", cleaned)
    cleaned = cleaned.strip("._ ")
    if not cleaned or cleaned in {".", ".."}:
        return fallback
    # Windows reserved device names
    reserved = {
        "CON", "PRN", "AUX", "NUL",
        "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
        "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
    }
    if cleaned.upper() in reserved:
        cleaned = f"{cleaned}_folder"
    return cleaned[:80]


def ensure_path_within_roots(target: Path, allowed_roots: Iterable[Path]) -> Path:
    """Resolve target path and confirm it lies strictly within one of the allowed root directories."""
    resolved_target = target.resolve()
    for root in allowed_roots:
        resolved_root = root.resolve()
        try:
            if resolved_target == resolved_root or resolved_target.is_relative_to(resolved_root):
                return resolved_target
        except AttributeError:
            # Fallback if needed
            if str(resolved_target).lower().startswith(str(resolved_root).lower()):
                return resolved_target
    raise SecurityValidationError(f"Access denied: path '{resolved_target}' is outside permitted directories.")


def validate_hex_color(color: str, default: str = "#2563EB") -> str:
    """Validate #RRGGBB hex color string."""
    val = (color or "").strip()
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", val):
        return val.upper()
    return default
