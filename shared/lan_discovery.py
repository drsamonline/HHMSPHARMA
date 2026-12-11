"""Pure-stdlib LAN discovery responder & browser (mDNS multicast + LAN UDP fallback)."""

import json
import socket
import struct
import threading
import time
from typing import Any, Dict, List

from shared.version import APP_VERSION

MDNS_GROUP = "224.0.0.251"
DISCOVERY_PORT = 5354
SERVICE_TYPE = "_hms-pharmacy._tcp.local."


def _local_lan_ip() -> str:
    """Best-effort LAN IP detection without external internet traffic."""
    try:
        hostname = socket.gethostname()
        ips = socket.gethostbyname_ex(hostname)[2]
        for ip in ips:
            if not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return "127.0.0.1"


class LanDiscoveryResponder:
    """Responds to LAN multicast and broadcast discovery probes with server IP/port."""

    def __init__(self, server_port: int, server_name: str = "HMS-Pharmacy-Server") -> None:
        self.server_port = server_port
        self.server_name = server_name
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._sock: socket.socket | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", DISCOVERY_PORT))
            mreq = struct.pack("4sl", socket.inet_aton(MDNS_GROUP), socket.INADDR_ANY)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        except OSError:
            sock.close()
            return
        sock.settimeout(0.5)
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, daemon=True, name="LanDiscoveryResponder")
        self._thread.start()

    def _serve(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                data, addr = self._sock.recvfrom(1024)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                msg = json.loads(data.decode("utf-8"))
            except Exception:
                continue
            if msg.get("query") == SERVICE_TYPE:
                reply = json.dumps(
                    {
                        "service": SERVICE_TYPE,
                        "name": self.server_name,
                        "ip": _local_lan_ip(),
                        "port": self.server_port,
                        "server_version": APP_VERSION,
                    }
                ).encode("utf-8")
                try:
                    self._sock.sendto(reply, addr)
                except OSError:
                    pass

    def stop(self) -> None:
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread:
            self._thread.join(timeout=2.0)


def discover_lan_servers(timeout_seconds: float = 1.2) -> List[Dict[str, Any]]:
    """Probe the LAN via mDNS multicast group and subnet broadcast; returns discovered servers."""
    found: Dict[str, Dict[str, Any]] = {}
    probe = json.dumps({"query": SERVICE_TYPE}).encode("utf-8")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(0.3)
    try:
        for target in [(MDNS_GROUP, DISCOVERY_PORT), ("255.255.255.255", DISCOVERY_PORT), ("127.0.0.1", DISCOVERY_PORT)]:
            try:
                sock.sendto(probe, target)
            except OSError:
                pass
        end = time.monotonic() + timeout_seconds
        while time.monotonic() < end:
            try:
                data, addr = sock.recvfrom(2048)
                info = json.loads(data.decode("utf-8"))
                if info.get("service") == SERVICE_TYPE:
                    host_ip = info.get("ip") or addr[0]
                    key = f"{host_ip}:{info.get('port')}"
                    info["ip"] = host_ip
                    found[key] = info
            except socket.timeout:
                continue
            except Exception:
                continue
    finally:
        sock.close()
    return list(found.values())
