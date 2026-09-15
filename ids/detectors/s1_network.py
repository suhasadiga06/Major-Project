"""Stage 1 -- network policy.

Source-IP allowlist, function-code whitelist, coil/register address-range
enforcement, and malformed-PDU rejection -- applied to the per-frame window
counts collectors/sniffer.py publishes. See that module's docstring for the
exact policy (what counts as unauthorised, bad function code, bad address,
malformed).

STATUS: logic-complete and wired to a real collector (ids/run.py), but the
sniffer itself hasn't been verified against a live capture yet -- this dev
machine's Npcap install can't actually sniff. Until it's confirmed working
on the real IDS laptop, a clean Stage 1 run could mean "no violations" or
"sniffer silently not receiving packets" -- those look identical from here.

Also not yet tracked: "unexpected unit-ID", called out in
docs/detection-design.md's Stage 1 row -- FeatureFrame has no counter for it.
Add one (and populate it from the sniffer) when that's worth doing.
"""
from __future__ import annotations

from ..frame import FeatureFrame
from .base import Detector, Verdict

# a window with this many bad packets of one kind maxes out confidence
_MAX_CONFIDENCE_AT = 5


class NetworkPolicy(Detector):
    stage = "s1"
    name = "network_policy"

    def check(self, frame: FeatureFrame) -> Verdict:
        violations = {
            "unauthorised_source": frame.unknown_src_pkts,
            "disallowed_function_code": frame.bad_fc_pkts,
            "out_of_range_address": frame.bad_addr_pkts,
            "malformed_pdu": frame.malformed_pkts,
        }
        hit = {k: v for k, v in violations.items() if v}
        if not hit:
            return Verdict.ok(self.stage)

        worst_type, worst_count = max(hit.items(), key=lambda kv: kv[1])
        confidence = min(1.0, worst_count / _MAX_CONFIDENCE_AT)
        return Verdict.alert(self.stage, alert_type=worst_type, confidence=confidence, **hit)
