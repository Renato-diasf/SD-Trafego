import logging
import random
import threading
import time

from src.broker import Broker
from src.config import TIME_EXCHANGE, TRAFFIC_EXCHANGE
from src.config import env, env_float
from src.logging_setup import configure_logging
from src.messages import Envelope, LamportClock

LOGGER = logging.getLogger(__name__)


class DriftClock:
    def __init__(self, drift_ppm: float) -> None:
        self.rate = 1.0 + (drift_ppm / 1_000_000.0)
        self.started_real = time.time()
        self.started_local = self.started_real
        self.offset = 0.0

    def now(self) -> float:
        elapsed = time.time() - self.started_real
        return self.started_local + elapsed * self.rate + self.offset

    def adjust_offset(self, offset: float) -> None:
        self.offset = (self.offset * 0.7) + (offset * 0.3)


class Sensor:
    def __init__(self) -> None:
        self.node_id = env("NODE_ID", "sensor-local")
        self.intersection_id = env("INTERSECTION_ID", "unknown")
        self.interval = env_float("PUBLISH_INTERVAL_SECONDS", 1.5)
        self.clock = LamportClock()
        self.physical = DriftClock(env_float("CLOCK_DRIFT_PPM", 0.0))
        self.broker = Broker()
        self.sequence = 0

    def start_time_sync_listener(self) -> None:
        listener = Broker()
        listener.connect()

        def on_time_response(_routing_key: str, body: bytes) -> None:
            envelope = Envelope.from_bytes(body)
            payload = envelope.payload
            local_receive = self.physical.now()
            local_send = payload["client_sent_at"]
            rtt = max(0.0, local_receive - local_send)
            estimated_server_time = payload["server_time"] + (rtt / 2.0)
            offset = estimated_server_time - local_receive
            self.physical.adjust_offset(offset)
            self.clock.observe(envelope.lamport)
            LOGGER.info(
                "Cristian sync: rtt=%.3fs offset_aplicado=%.3fs relogio_ajustado=%.3f",
                rtt,
                offset,
                self.physical.now(),
            )

        listener.subscribe(TIME_EXCHANGE, [f"time.response.{self.node_id}"], on_time_response)
        threading.Thread(target=listener.start_consuming, daemon=True).start()

    def request_time_sync(self) -> None:
        envelope = Envelope(
            kind="time_request",
            node_id=self.node_id,
            lamport=self.clock.tick(),
            payload={"client_sent_at": self.physical.now()},
        )
        self.broker.publish(TIME_EXCHANGE, "time.request", envelope.to_bytes())

    def publish_telemetry(self) -> None:
        self.sequence += 1
        vehicle_count = random.randint(0, 80)
        avg_speed = round(random.uniform(8.0, 62.0), 2)
        payload = {
            "sensor_id": self.node_id,
            "intersection_id": self.intersection_id,
            "sequence": self.sequence,
            "vehicle_count": vehicle_count,
            "avg_speed_kmh": avg_speed,
            "measured_at_adjusted": self.physical.now(),
        }
        envelope = Envelope(
            kind="traffic_telemetry",
            node_id=self.node_id,
            lamport=self.clock.tick(),
            payload=payload,
        )
        self.broker.publish(TRAFFIC_EXCHANGE, "traffic.telemetry", envelope.to_bytes())
        LOGGER.info(
            "PUBLICADO seq=%s lamport=%s cruzamento=%s fluxo=%s velocidade=%.2f",
            self.sequence,
            envelope.lamport,
            self.intersection_id,
            vehicle_count,
            avg_speed,
        )

    def run(self) -> None:
        configure_logging()
        self.broker.connect()
        self.start_time_sync_listener()
        LOGGER.info("sensor iniciado com drift artificial; publicando telemetria")
        last_sync = 0.0
        while True:
            now = time.time()
            if now - last_sync > 10:
                self.request_time_sync()
                last_sync = now
            self.publish_telemetry()
            time.sleep(self.interval + random.uniform(0.0, 0.4))


if __name__ == "__main__":
    Sensor().run()
