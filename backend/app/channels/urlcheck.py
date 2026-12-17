"""A partner gives us an address we will call from our server. Make sure it cannot be used to reach
our own network (SSRF): https only, and every address the name resolves to must be a public one."""

import ipaddress
import socket
from urllib.parse import urlsplit


def resolve_host(host: str, port: int) -> list[str]:
    """Replaced in tests."""
    return sorted({info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})


def check_callback_url(url: str) -> str | None:
    """None when the address is fine, otherwise a sentence for the person who typed it."""
    try:
        parts = urlsplit(url)
        port = parts.port or 443
    except ValueError:
        return "That is not a valid web address."
    if parts.scheme != "https":
        return "The address must start with https://"
    if not parts.hostname:
        return "That is not a valid web address."
    if parts.username or parts.password:
        return "Leave the user name and password out of the address."
    host = parts.hostname
    try:
        addresses = [ipaddress.ip_address(host).compressed]
    except ValueError:
        if host.lower() in ("localhost",) or host.lower().endswith((".local", ".internal", ".localhost")):
            return "That address points at a private network."
        try:
            addresses = resolve_host(host, port)
        except (socket.gaierror, UnicodeError, OSError):
            return "That address does not resolve. Check the spelling."
    if not addresses:
        return "That address does not resolve. Check the spelling."
    for a in addresses:
        ip = ipaddress.ip_address(a)
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped
        if not ip.is_global:
            return "That address points at a private network."
    return None
