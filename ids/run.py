"""IDS entrypoint.

    python -m ids.run

Section B, in progress: poller.py, arduino.py, sniffer.py, Stage 1
(network_policy), and Stage 4 (availability) are wired in. Stages 2 + 3
(threshold, rate-of-change) are next per docs/detection-design.md's build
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
    from .detectors.s4_availability import Availability

    collectors: list = [
        PollerCollector(CONFIG),
        ArduinoCollector(CONFIG),
        SnifferCollector(CONFIG),
    ]
    detectors: list = [NetworkPolicy(CONFIG), Availability(CONFIG)]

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
