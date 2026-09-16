"""IDS entrypoint.

    python -m ids.run

Section B, in progress: poller.py, arduino.py, sniffer.py, and Stages 1-4
(network_policy, threshold, rate_of_change, availability) are wired in.
Stage 5 (sequence/replay) is next per docs/detection-design.md's build
order.
"""
from __future__ import annotations

import logging

from .config import CONFIG
from .pipeline import Pipeline


def build() -> Pipeline:
    from .collectors.arduino import ArduinoCollector
    from .collectors.poller import PollerCollector
    from .collectors.sniffer import SnifferCollector
    from .detectors.s1_network import NetworkPolicy
    from .detectors.s2_threshold import Threshold
    from .detectors.s3_rate import RateOfChange
    from .detectors.s4_availability import Availability

    collectors: list = [
        PollerCollector(CONFIG),
        ArduinoCollector(CONFIG),
        SnifferCollector(CONFIG),
    ]
    detectors: list = [
        NetworkPolicy(CONFIG),
        Threshold(CONFIG),
        RateOfChange(CONFIG),
        Availability(CONFIG),
    ]

    return Pipeline(CONFIG, collectors=collectors, detectors=detectors)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
    )
    pipe = build()
    try:
        pipe.run()
    except KeyboardInterrupt:
        pipe.stop()


if __name__ == "__main__":
    main()
