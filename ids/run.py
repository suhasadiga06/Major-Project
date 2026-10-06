"""IDS entrypoint.

    python -m ids.run

Section B, in progress: poller.py, arduino.py, sniffer.py, and Stages 1-7
(network_policy, threshold, rate_of_change, availability, sequence_replay,
physics_validation -- 6a/6b/6c/6e, ml_classifier) are wired in, plus
ids/bridge.py (the FDIA target -- see plc-config/README.md) and the
ids/dashboard/ operator view. Stage 7 runs in SHADOW MODE (see
ids/detectors/s7_ml.py) -- computed and visible every tick, excluded from
incident-triggering until it's retrained on a properly-sized dataset.
Stage 6d is next per docs/detection-design.md's build order.
"""
from __future__ import annotations

import logging
import threading

from .bridge import FDIABridge
from .config import CONFIG
from .gateway import Gateway
from .netdetect import network_problems
from .pipeline import Pipeline

log = logging.getLogger("ids.run")


def build() -> tuple[Pipeline, FDIABridge]:
    from .collectors.arduino import ArduinoCollector
    from .collectors.poller import PollerCollector
    from .collectors.sniffer import SnifferCollector
    from .detectors.s1_network import NetworkPolicy
    from .detectors.s2_threshold import Threshold
    from .detectors.s3_rate import RateOfChange
    from .detectors.s4_availability import Availability
    from .detectors.s5_sequence import SequenceReplay
    from .detectors.s6_physics import PhysicsValidation
    from .detectors.s7_ml import MLClassifier

    arduino = ArduinoCollector(CONFIG)
    collectors: list = [
        PollerCollector(CONFIG),
        arduino,
        SnifferCollector(CONFIG),
    ]
    detectors: list = [
        NetworkPolicy(CONFIG),
        Threshold(CONFIG),
        RateOfChange(CONFIG),
        Availability(CONFIG),
        SequenceReplay(CONFIG),
        PhysicsValidation(CONFIG),
        MLClassifier(CONFIG),
    ]

    # Stage 7 taken live 2026-09-18 (was shadow mode -- see ids/detectors/s7_ml.py's
    # docstring for the original reasoning). Known residual risk at this accuracy
    # level (0.94, and untrained on unauthorized_write/dos_write_flood): a live
    # false positive is possible, not just theoretical -- accepted deliberately,
    # not overlooked.
    pipeline = Pipeline(CONFIG, collectors=collectors, detectors=detectors, shadow_stages=frozenset())
    # Shares the SAME ArduinoCollector instance the pipeline reads from --
    # the bridge is a second, independent consumer of it (writing OUT to the
    # PLC), not a third sensor source.
    bridge = FDIABridge(CONFIG, arduino)
    gateway = Gateway(CONFIG, on_block=pipeline.record_gateway_block)
    return pipeline, bridge, gateway


def _start_dashboard(pipe: Pipeline) -> None:
    from .dashboard.server import create_app

    dash_cfg = CONFIG.get("dashboard", {})
    if not dash_cfg.get("enabled", True):
        return
    app = create_app(pipe)
    host = dash_cfg.get("host", "127.0.0.1")
    port = int(dash_cfg.get("port", 5051))
    thread = threading.Thread(
        target=app.run,
        kwargs={"host": host, "port": port, "debug": False, "use_reloader": False},
        daemon=True,
        name="dashboard",
    )
    thread.start()
    log.info("dashboard: http://%s:%d", host, port)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
    )
    for problem in network_problems(CONFIG):
        log.warning("%s  ->  run `python -m ids.netfix`", problem)
    pipe, bridge, gateway = build()
    _start_dashboard(pipe)
    bridge.start()
    if CONFIG.get("gateway", {}).get("enabled", True):
        gateway.start_in_thread()
    try:
        pipe.run()
    except KeyboardInterrupt:
        pass
    finally:
        # Must run on ANY exit path, not just Ctrl+C -- pipe.stop() closes
        # the ParquetWriter and writes its footer. A run that dies from an
        # uncaught collector/detector exception previously skipped this,
        # leaving a footerless, unreadable .parquet file (confirmed: 4 of 9
        # recorded normal-operation sessions in data/normal/ were corrupted
        # this way before this fix).
        pipe.stop()
        bridge.stop()
        gateway.stop()


if __name__ == "__main__":
    main()
