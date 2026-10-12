"""Loopback tests for the IEC 104 outstation: a real IEC 104 client talks to a real outstation over TCP on 127.0.0.1,
with an in-memory coil instead of the PLC, so no motor or Pi is involved.

    python -m pytest outstation/test_outstation.py -q
"""
from __future__ import annotations

import random
import time

import c104
import pytest

from outstation.iec104_client import ControlCentre
from outstation.iec104_outstation import Outstation, SimBackend

# a fresh random block of ports each run: a port still in TIME_WAIT from the previous run can silently fail to bind on Windows
_port = iter(range(random.randint(25000, 60000), 65000))


@pytest.fixture
def make_outstation():
    started: list[Outstation] = []

    def make(**kw):
        kw.setdefault("min_interval_s", 0.0)
        kw.setdefault("listen_ip", "127.0.0.1")
        port = next(_port)
        out = Outstation(SimBackend(), port=port, **kw)
        out.start(poll_period_s=0.2)
        started.append(out)
        return out, port

    yield make
    for out in started:
        out.stop()


def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def test_on_then_off_drives_the_coil_and_reports_state(make_outstation):
    out, port = make_outstation()
    with ControlCentre("127.0.0.1", port) as cc:
        assert cc.wait_state() is False                  # start-up interrogation: coil is off
        assert cc.command(True) is True                  # positive confirmation
        assert out.backend.read() is True
        assert wait_for(lambda: bool(cc.status.value))   # the outstation reports the new state spontaneously
        assert cc.command(False) is True
        assert out.backend.read() is False
        assert wait_for(lambda: not bool(cc.status.value))
    assert out.backend.writes == [True, False]


def test_interlock_rejects_a_second_command_inside_the_interval(make_outstation):
    out, port = make_outstation(min_interval_s=2.0)
    with ControlCentre("127.0.0.1", port) as cc:
        assert cc.command(True) is True
        assert cc.command(False) is False                # too soon: negative confirmation, not forwarded
    assert out.backend.writes == [True]
    assert [c[2] for c in out.commands] == ["ok", "rejected: interlock"]


def test_select_before_operate_executes_only_after_select(make_outstation):
    out, port = make_outstation(select_before_operate=True)
    with ControlCentre("127.0.0.1", port, select=True) as cc:
        assert cc.command(True) is True                  # the client library sends SELECT then EXECUTE
    assert out.backend.writes == [True]


def test_direct_execute_is_refused_by_a_select_before_operate_outstation(make_outstation):
    out, port = make_outstation(select_before_operate=True)
    with ControlCentre("127.0.0.1", port, select=False) as cc:
        assert cc.command(True) is False
    assert out.backend.writes == []


def test_source_not_on_the_allowlist_is_refused(make_outstation):
    out, port = make_outstation(allow=["10.9.9.9"])
    with pytest.raises(ConnectionError):
        with ControlCentre("127.0.0.1", port, timeout_s=2.0):
            pass
    assert wait_for(lambda: "127.0.0.1" in out.refused_connections)
    assert out.backend.writes == []


def test_allowlisted_source_is_accepted(make_outstation):
    out, port = make_outstation(allow=["127.0.0.1"])
    with ControlCentre("127.0.0.1", port) as cc:
        assert cc.command(True) is True
    assert out.backend.writes == [True]


def test_command_to_an_unknown_ioa_does_nothing(make_outstation):
    out, port = make_outstation()
    with ControlCentre("127.0.0.1", port, ioa_cmd=555) as cc:    # the outstation has no point 555
        cc.command(True)                                         # whether the client library reports this as a failure is timing-dependent
        time.sleep(0.5)
    assert out.backend.writes == []                              # what matters: nothing was forwarded to the PLC


def test_command_to_the_wrong_station_does_nothing(make_outstation):
    out, port = make_outstation()
    with ControlCentre("127.0.0.1", port, ca=9) as cc:           # the outstation is CA 1
        cc.command(True)                                         # the library sends no negative reply for an unknown CA
        time.sleep(0.5)
    assert out.backend.writes == []                              # what matters: nothing was forwarded to the PLC
