"""Encrypt using pywebpush. Own the HTTPS transport so redirects and DNS cannot escape policy."""

import asyncio
import base64
import ipaddress
import json
import re
import socket
from datetime import timedelta
from urllib.parse import urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pywebpush import WebPusher

DESTINATIONS = {
    "fcm.googleapis.com": "/",
    "updates.push.services.mozilla.com": "/wpush/",
    "web.push.apple.com": "/",
}


def decode(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", value):
        raise ValueError("Invalid key")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def destination(endpoint):
    url = urlsplit(endpoint)
    if (
        len(endpoint) > 2048
        or not endpoint.isascii()
        or any(ord(c) <= 32 or ord(c) == 127 for c in endpoint)
        or url.scheme != "https"
        or url.netloc not in DESTINATIONS
        or url.query
        or url.fragment
        or not re.fullmatch(r"/[a-zA-Z0-9_:/=-]+", url.path)
        or not url.path.startswith(DESTINATIONS[url.netloc])
    ):
        raise ValueError("Unsupported push endpoint")
    return url


def validate_subscription(endpoint, p256dh, auth):
    destination(endpoint)
    key = decode(p256dh)
    if len(key) != 65 or key[0] != 4 or len(decode(auth)) != 16:
        raise ValueError("Invalid subscription keys")
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), key)


def vapid_key(settings):
    raw = settings.vapid_private_key.get_secret_value().strip()
    if raw.startswith("-----BEGIN"):
        key = serialization.load_pem_private_key(raw.encode(), password=None)
    else:
        blob = decode(raw)
        key = (
            ec.derive_private_key(int.from_bytes(blob, "big"), ec.SECP256R1())
            if len(blob) == 32
            else serialization.load_der_private_key(blob, password=None)
        )
    if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(key.curve, ec.SECP256R1):
        raise ValueError("Invalid VAPID configuration")
    public = key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    if public != decode(settings.vapid_public_key) or not settings.vapid_subject.startswith(
        ("mailto:", "https://")
    ):
        raise ValueError("Invalid VAPID configuration")
    return key


async def send(settings, row, now, ttl):
    url = destination(row["endpoint"])
    records = await asyncio.get_running_loop().getaddrinfo(url.netloc, 443, type=socket.SOCK_STREAM)
    addresses = [ipaddress.ip_address(str(r[4][0])) for r in records]
    if not addresses or not all(ip.is_global and not ip.is_multicast for ip in addresses):
        raise ValueError("Unsupported push destination")
    key = vapid_key(settings)
    token = jwt.encode(
        {
            "sub": settings.vapid_subject,
            "aud": "https://" + url.netloc,
            "exp": now + timedelta(hours=1),
        },
        key,
        algorithm="ES256",
    )
    body = WebPusher(
        {"endpoint": row["endpoint"], "keys": {"p256dh": row["p256dh"], "auth": row["auth"]}}
    ).encode(
        json.dumps({"binding": str(row["subscription_id"]), "id": row["notification_id"]}).encode()
    )
    # The direct transport sends exactly one request and avoids logging the secret endpoint.
    async with httpx.AsyncHTTPTransport(trust_env=False) as transport:
        target = httpx.URL(row["endpoint"]).copy_with(host=str(addresses[0]))
        request = httpx.Request(
            "POST",
            target,
            content=body["body"],
            headers={
                "Host": url.netloc,
                "TTL": str(ttl),
                "Content-Encoding": "aes128gcm",
                "Content-Type": "application/octet-stream",
                "Urgency": "high" if row["urgent"] else "normal",
                "Authorization": f"vapid t={token}, k={settings.vapid_public_key}",
            },
            extensions={"sni_hostname": url.netloc},
        )
        response = await transport.handle_async_request(request)
        try:
            return response.status_code, response.headers.get("retry-after")
        finally:
            await response.aclose()
