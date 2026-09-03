"""IDS entrypoint.

    python -m ids.run

Section A: runs the bare pipeline (no collectors/detectors registered yet) so
the store and loop timing can be exercised. As collectors/detectors land in
section B, register them in `build()`.
"""
from __future__ import annotations

import logging

from .config import CONFIG
from .pipeline import Pipeline


def build() -> Pipeline:
    collectors: list = []
    detectors: list = []

    # --- section B: uncomment as implemented -------------------------------
    # from .collectors.arduino import ArduinoCollector
    # from .collectors.sniffer import SnifferCollector
    # from .collectors.poller import PollerCollector
    # collectors += [ArduinoCollector(CONFIG), SnifferCollector(CONFIG), PollerCollector(CONFIG)]
    #
    # from .detectors.s1_network import NetworkPolicy
    # from .detectors.s4_availability import Availability
    # detectors += [NetworkPolicy(CONFIG), Availability(CONFIG)]
    # ---------------------------------------------------------------------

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
