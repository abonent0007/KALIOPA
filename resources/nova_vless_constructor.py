"""Ручной конструктор Xray-профилей: VLESS / VMess / Trojan / Shadowsocks.

По логике конструкторов Xray: поля вводятся вручную (или генерируются), на выходе
— ссылка `vless://…`/`trojan://…`/`vmess://…`/`ss://…`, которую Nova импортирует
в группу «VLESS» как обычный профиль подписки.
"""

from __future__ import annotations

__all__ = ["PROTOCOLS", "normalize", "build_uri", "random_uuid"]

import base64
import json
import random
import re
import urllib.parse

PROTOCOLS = ("vless", "vmess", "trojan", "ss")
NETWORKS = ("tcp", "ws", "grpc", "h2", "httpupgrade", "xhttp")
SECURITY = ("none", "tls", "reality")

DEFAULTS = {
    "protocol": "vless",
    "remark": "Xray manual",
    "host": "",
    "port": 443,
    "uuid": "",
    "password": "",
    "encryption": "auto",
    "alter_id": 0,
    "flow": "",
    "network": "tcp",
    "security": "none",
    "sni": "",
    "fp": "chrome",
    "alpn": "",
    "path": "",
    "host_header": "",
    "header_type": "",
    "service_name": "",
    "mode": "",
    "authority": "",
    "pbk": "",
    "sid": "",
    "spx": "",
    "method": "aes-128-gcm",
}

_HOST_RE = re.compile(r"^[A-Za-z0-9._:-]{1,255}$")
_REMARKS_RE = re.compile(r"[^A-Za-z0-9._ -]")


def random_uuid(rng: random.Random = None) -> str:
    rng = rng or random
    raw = bytes(rng.randrange(256) for _ in range(16))
    raw = bytearray(raw)
    raw[6] = (raw[6] & 0x0F) | 0x40
    raw[8] = (raw[8] & 0x3F) | 0x80
    return "-".join((bytes(raw[0:4]).hex(), bytes(raw[4:6]).hex(),
                     bytes(raw[6:8]).hex(), bytes(raw[8:10]).hex(),
                     bytes(raw[10:16]).hex()))


def _clamp(value, default, low, high):
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def normalize(raw) -> dict:
    """Поля конструктора безопасные для сборки ссылки."""
    data = raw if isinstance(raw, dict) else {}
    fields = dict(DEFAULTS)
    protocol = str(data.get("protocol") or "vless").strip().lower()
    fields["protocol"] = protocol if protocol in PROTOCOLS else "vless"
    remark = _REMARKS_RE.sub("_", str(data.get("remark") or "").strip())[:60]
    fields["remark"] = remark or "Xray manual"
    host = str(data.get("host") or "").strip().rstrip(".")
    fields["host"] = host if host and _HOST_RE.match(host) else ""
    fields["port"] = _clamp(data.get("port"), 443, 1, 65535)
    fields["uuid"] = str(data.get("uuid") or "").strip()
    fields["password"] = str(data.get("password") or "").strip()
    fields["encryption"] = str(data.get("encryption") or "auto").strip()
    fields["alter_id"] = _clamp(data.get("alter_id"), 0, 0, 65535)
    fields["flow"] = str(data.get("flow") or "").strip()
    network = str(data.get("network") or "tcp").strip().lower()
    fields["network"] = network if network in NETWORKS else "tcp"
    security = str(data.get("security") or "none").strip().lower()
    fields["security"] = security if security in SECURITY else "none"
    for key in ("sni", "fp", "alpn", "path", "host_header", "header_type",
                "service_name", "mode", "authority", "pbk", "sid", "spx", "method"):
        fields[key] = str(data.get(key) or "").strip()
    return fields


def _query(fields) -> str:
    params = {
        "type": fields["network"] or "tcp",
        "security": fields["security"] or "none",
    }
    mapping = {
        "sni": "sni", "fp": "fp", "alpn": "alpn", "pbk": "pbk", "sid": "sid",
        "spx": "spx", "flow": "flow", "path": "path", "host": "host_header",
        "headerType": "headerType", "serviceName": "serviceName",
        "mode": "mode", "authority": "authority",
    }
    for key, name in mapping.items():
        value = fields.get(key)
        if value:
            params[name] = value
    return urllib.parse.urlencode(params, safe="")


def build_uri(fields) -> tuple[str, str]:
    """`(uri, ошибка)`; пустая ошибка — ссылка готова."""
    fields = normalize(fields)
    protocol = fields["protocol"]
    host = fields["host"]
    if not host:
        return "", "не задан адрес сервера"
    port = fields["port"]
    name = urllib.parse.quote(fields["remark"], safe="")
    if protocol == "vmess":
        if not fields["uuid"]:
            return "", "не задан UUID"
        body = {
            "v": "2", "ps": fields["remark"], "add": host, "port": str(port),
            "id": fields["uuid"], "aid": str(fields["alter_id"]),
            "scy": fields["encryption"] or "auto",
            "net": fields["network"] or "tcp",
            "type": fields["header_type"] or "none",
            "host": fields["host_header"], "path": fields["path"],
            "tls": fields["security"] if fields["security"] != "none" else "",
            "sni": fields["sni"], "fp": fields["fp"], "alpn": fields["alpn"],
        }
        encoded = base64.b64encode(json.dumps(body, ensure_ascii=False).encode("utf-8"))
        return f"vmess://{encoded.decode('ascii')}", ""
    if protocol == "ss":
        userinfo = base64.b64encode(
            f"{fields['method']}:{fields['password']}".encode("utf-8")).decode("ascii")
        return f"ss://{userinfo}@{host}:{port}#{name}", ""
    if protocol == "trojan":
        if not fields["password"]:
            return "", "не задан пароль Trojan"
        return (f"trojan://{urllib.parse.quote(fields['password'], safe='')}"
                f"@{host}:{port}?{_query(fields)}#{name}", "")
    if not fields["uuid"]:
        return "", "не задан UUID"
    return (f"vless://{urllib.parse.quote(fields['uuid'], safe='')}"
            f"@{host}:{port}?{_query(fields)}#{name}", "")
