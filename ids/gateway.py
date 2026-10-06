"""Active defense layer -- a Modbus TCP security gateway sitting in front
of the real PLC (bump-in-the-wire), separate from the passive IDS pipeline
in pipeline.py/run.py. This is the "before vs after" component of the
project: Stages 1-7 above only ever ALERT on a violation after the fact;
this actively REJECTS it before it ever reaches the PLC.

Toggle: `gateway.state_path` (data/gateway_state.json, {"security_enabled":
bool}) is read fresh on every single request and flipped by the dashboard's
Security Gateway switch (ids/dashboard/server.py) -- no restart needed.
With it OFF, the gateway is a pure passthrough proxy: every attack in
attack/ succeeds exactly as documented all session. With it ON, any source
IP not in `network.allowlist` (i.e. the Kali laptop) is rejected at the
gateway, never reaching the PLC at all -- reads and writes alike.

Design maps 1:1 onto the attacks already built and live-tested against
this PLC (see attack/README.md, CLAUDE.md):
  RULE A (access control): reject any WRITE (function code 5/6/15/16) whose
    source IP isn't in `network.allowlist`. Alone, this defeats
    unauthorized_write, dos_flood's write-flood, fdia_inject, and
    stealthy_creep -- all four are writes from a non-allowlisted host
    (Kali), regardless of how each one is individually disguised.
  RULE C (replay rejection): reject an exact repeat of (source IP,
    transaction ID, PDU bytes) within `network.replay_window_s` -- the
    same signature Stage 5 (sequence_replay) already treats as a replay.
    Needed separately from Rule A because `replay` crafts a READ request,
    which Rule A's write-only check doesn't touch.
  RULE L (physics-triggered lockdown): reject ALL writes, from ANY source
    (even an allowlisted one), while `lockdown` is set in the state file.
    Rules A/C only ever look at the wire (source IP, replay signature) --
    they have no sensor data, so they can't tell a legitimate write from
    one that corrupted a value the physics check (Stage 6) can prove is
    wrong. See ids/lockdown.py: it flips this flag when Stage 6 raises an
    FDIA-class incident, closing that gap without this file ever needing
    to know anything about physics itself. Checked BEFORE Rule A's
    `security_enabled` gate -- lockdown is an emergency override, not part
    of the optional on/off toggle. Reads always still pass, so the operator
    keeps visibility while writes are blocked. Cleared from the dashboard
    (Security Gateway panel's "Clear lockdown" control) once investigated.

Deliberately a raw byte-level TCP proxy, not a second pymodbus server: only
the fixed 7-byte MBAP header and the PDU's first byte (function code) need
parsing to make an allow/deny decision. An ALLOWED request's bytes are
forwarded to the real PLC verbatim and its response piped back unmodified,
so this never has to reimplement Modbus PDU semantics -- only pymodbus's
already-correct (de)serialization is trusted for the actual protocol.

    python -m ids.gateway
"""
from __future__ import annotations

import contextlib
import json
import logging
import pathlib
import socket
import struct
import threading
import time

from .config import CONFIG, load as load_config

log = logging.getLogger("gateway")

_WRITE_FUNCTION_CODES = {5, 6, 15, 16}
_MBAP_LEN = 7  # transaction_id(2) + protocol_id(2) + length(2) + unit_id(1)


class SecurityState:
    """Re-reads the toggle file on every check -- a few dozen bytes, cheap
    enough to check per-request -- so the dashboard (a different process)
    can flip enforcement with no IPC beyond the filesystem."""

    def __init__(self, path: pathlib.Path):
        self.path = path
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"security_enabled": False, "lockdown": False}))

    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except (OSError, json.JSONDecodeError):
            return {}

    @property
    def enabled(self) -> bool:
        return bool(self._read().get("security_enabled", False))

    @property
    def lockdown(self) -> bool:
        return bool(self._read().get("lockdown", False))

    def set(self, enabled: bool) -> None:
        state = self._read()
        state["security_enabled"] = enabled
        self.path.write_text(json.dumps(state))


class ReplayGuard:
    """RULE C -- see module docstring."""

    def __init__(self, window_s: float):
        self.window_s = window_s
        self._seen: dict[tuple, float] = {}
        self._seen_x: dict[tuple, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def is_replay(self, src_ip: str, txn_id: int, pdu: bytes, src_port: int = 0,
                  first_on_conn: bool = False) -> bool:
        # Txn IDs are per-TCP-connection, and two legit clients on one host
        # (poller, HMI) collide on identical (txn, PDU) across their own
        # long-lived connections. So a repeat counts as a replay when it is on
        # the SAME connection, or when it is the FIRST request on a fresh
        # connection (attack/replay.py resends over new connections; legit
        # pymodbus clients open with txn 1, excluded).
        key = (src_ip, src_port, txn_id, pdu)
        xkey = (src_ip, txn_id, pdu)
        now = time.time()
        with self._lock:
            cutoff = now - self.window_s
            for stale_key in [k for k, ts in self._seen.items() if ts < cutoff]:
                del self._seen[stale_key]
            for stale_key in [k for k, (_, ts) in self._seen_x.items() if ts < cutoff]:
                del self._seen_x[stale_key]
            seen_before = key in self._seen
            xprev = self._seen_x.get(xkey)
            self._seen[key] = now
            self._seen_x[xkey] = (src_port, now)
        if seen_before:
            return True
        return first_on_conn and txn_id != 1 and xprev is not None and xprev[0] != src_port


def _recv_exact(sock: socket.socket, n: int) -> bytes | None:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


GATEWAY_REJECT_CODE = 0x0A  # Modbus "Gateway Path Unavailable" -- attack/lib.py recognises it as "blocked by the security gateway"


def _exception_response(txn_id: int, unit_id: int, function_code: int, exc_code: int = GATEWAY_REJECT_CODE) -> bytes:
    """A well-formed Modbus exception (default 0x0A, distinct from anything the
    PLC itself returns, so a client can tell "gateway policy said no" from "the
    PLC errored"; was 0x01 Illegal Function, indistinguishable from a PLC error) so a
    blocked client's own Modbus library returns a clean error instead of
    hanging until its read timeout -- easier to verify live than a silent
    connection drop, without weakening the block itself."""
    pdu = bytes([function_code | 0x80, exc_code])
    header = struct.pack(">HHHB", txn_id, 0, len(pdu) + 1, unit_id)
    return header + pdu


class Gateway:
    def __init__(self, cfg: dict | None = None, on_block=None):
        # on_block(reason, src_ip, function_code, txn_id) is called for every
        # rejection so the IDS can record it as an incident. Optional: the
        # standalone `python -m ids.gateway` runs without it.
        self.on_block = on_block
        self.cfg = cfg or load_config()
        gw = self.cfg["gateway"]
        self.listen_host = gw["listen_host"]
        self.listen_port = gw["listen_port"]
        self.upstream_ip = self.cfg["plc"]["ip"]
        self.upstream_port = self.cfg["plc"]["port"]
        self.allowlist = set(self.cfg["network"]["allowlist"])
        self.state = SecurityState(pathlib.Path(gw["state_path"]))
        self.replay_guard = ReplayGuard(float(self.cfg["network"].get("replay_window_s", 60.0)))
        self._running = False
        self._srv: socket.socket | None = None

    def _evaluate(self, src_ip: str, txn_id: int, pdu: bytes, src_port: int = 0,
                  first_on_conn: bool = False) -> str | None:
        """None if allowed; otherwise a short reason logged and reported."""
        function_code = pdu[0]
        state = self.state._read()   # one file read per request, so the three checks below agree
        # OFF = pure passthrough. Nothing below applies -- not the source check,
        # not replay, and NOT lockdown. (Lockdown used to be checked first, so a
        # latched lockdown kept blocking writes with the switch OFF: "OFF" did
        # not mean off, and no toggle could unblock anything.)
        if not state.get("security_enabled", False):
            return None
        # ON, rule 1: a source that is not in network.allowlist is blocked
        # outright -- reads and writes alike. Simple IP-level rule.
        if src_ip not in self.allowlist:
            return ("unauthorized_write_rejected" if function_code in _WRITE_FUNCTION_CODES
                    else "unauthorized_source_rejected")
        # ON, rule 2: physics lockdown -- even allowlisted clients cannot write.
        if state.get("lockdown", False) and function_code in _WRITE_FUNCTION_CODES:
            return "lockdown_rejected"
        # ON, rule 3: replay of an exact captured request.
        if self.replay_guard.is_replay(src_ip, txn_id, pdu, src_port, first_on_conn):
            return "replay_rejected"
        return None

    def _handle_client(self, client_sock: socket.socket, addr: tuple) -> None:
        src_ip = addr[0]
        upstream: socket.socket | None = None
        first_on_conn = True
        try:
            upstream = socket.create_connection((self.upstream_ip, self.upstream_port), timeout=5)
            while True:
                header = _recv_exact(client_sock, _MBAP_LEN)
                if header is None:
                    break
                txn_id, _proto_id, length, unit_id = struct.unpack(">HHHB", header)
                pdu = _recv_exact(client_sock, length - 1)
                if pdu is None:
                    break

                reason = self._evaluate(src_ip, txn_id, pdu, addr[1], first_on_conn)
                first_on_conn = False
                if reason:
                    log.warning("BLOCKED %s: src=%s fc=%d txn=%d", reason, src_ip, pdu[0], txn_id)
                    if self.on_block is not None:
                        try:
                            self.on_block(reason, src_ip, pdu[0], txn_id)
                        except Exception:  # noqa: BLE001 -- recording must never stop enforcement
                            log.exception("on_block callback failed")
                    client_sock.sendall(_exception_response(txn_id, unit_id, pdu[0]))
                    continue

                upstream.sendall(header + pdu)
                resp_header = _recv_exact(upstream, _MBAP_LEN)
                if resp_header is None:
                    break
                _, _, resp_len, _ = struct.unpack(">HHHB", resp_header)
                resp_pdu = _recv_exact(upstream, resp_len - 1)
                if resp_pdu is None:
                    break
                client_sock.sendall(resp_header + resp_pdu)
        except (ConnectionError, OSError, struct.error) as e:
            log.debug("client %s disconnected: %s", src_ip, e)
        finally:
            client_sock.close()
            if upstream:
                upstream.close()

    def run(self) -> None:
        self._running = True
        self._srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._srv.bind((self.listen_host, self.listen_port))
        self._srv.listen(16)
        log.info("gateway listening on %s:%d -> upstream %s:%d (security %s)",
                  self.listen_host, self.listen_port, self.upstream_ip, self.upstream_port,
                  "ON" if self.state.enabled else "OFF")
        try:
            while self._running:
                try:
                    client_sock, addr = self._srv.accept()
                except OSError:
                    break
                threading.Thread(target=self._handle_client, args=(client_sock, addr), daemon=True).start()
        finally:
            self._srv.close()

    def start_in_thread(self) -> threading.Thread:
        t = threading.Thread(target=self.run, daemon=True, name="gateway")
        t.start()
        return t

    def stop(self) -> None:
        self._running = False
        if self._srv:
            with contextlib.suppress(OSError):
                self._srv.shutdown(socket.SHUT_RDWR)
            self._srv.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s")
    Gateway(CONFIG).run()


if __name__ == "__main__":
    main()
