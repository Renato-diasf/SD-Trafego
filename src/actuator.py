import heapq
import logging
import threading
import time
from typing import Any

from src.broker import Broker
from src.checkpoint import Checkpoint
from src.config import CONTROL_EXCHANGE, TRAFFIC_EXCHANGE, env, env_int
from src.config import env_float
from src.logging_setup import configure_logging
from src.messages import Envelope, LamportClock

LOGGER = logging.getLogger(__name__)


class Actuator:
    def __init__(self) -> None:
        self.node_id = env("NODE_ID", "actuator-local")
        self.actuator_id = env_int("ACTUATOR_ID", 1)
        self.total_actuators = env_int("TOTAL_ACTUATORS", 4)
        self.quorum = (self.total_actuators // 2) + 1
        self.clock = LamportClock()
        self.broker = Broker()
        self.control_broker = Broker()
        self.checkpoint = Checkpoint(env("CHECKPOINT_PATH", f"/state/{self.node_id}.json"))
        state = self.checkpoint.load({"processed": 0, "last_lamport": 0, "phase": "RED"})
        self.processed = int(state["processed"])
        self.clock.value = int(state["last_lamport"])
        self.phase = str(state["phase"])
        self.heartbeats: dict[int, float] = {self.actuator_id: time.time()}
        self.leader_id: int | None = None
        self.safe_mode = True
        self.holdback_seconds = env_float("PROCESSING_HOLDBACK_SECONDS", 4.5)
        self.buffer: list[tuple[int, str, float, dict[str, Any], Envelope]] = []
        self.seen_messages: set[str] = set()
        self.buffer_lock = threading.Lock()

    def checkpoint_state(self) -> None:
        self.checkpoint.save(
            {
                "processed": self.processed,
                "last_lamport": self.clock.value,
                "phase": self.phase,
                "leader_id": self.leader_id,
                "safe_mode": self.safe_mode,
            }
        )

    def alive_ids(self) -> set[int]:
        deadline = time.time() - 6.0
        return {node_id for node_id, seen_at in self.heartbeats.items() if seen_at >= deadline}

    def elect_leader(self) -> None:
        alive = self.alive_ids()
        previous_leader = self.leader_id
        previous_safe = self.safe_mode
        if len(alive) < self.quorum:
            self.leader_id = None
            self.safe_mode = True
        else:
            self.leader_id = max(alive)
            self.safe_mode = False
        if previous_leader != self.leader_id or previous_safe != self.safe_mode:
            if self.safe_mode:
                LOGGER.warning(
                    "SEM QUORUM: vivos=%s quorum=%s -> modo de seguranca, sem lider",
                    sorted(alive),
                    self.quorum,
                )
            else:
                LOGGER.info(
                    "ELEICAO BULLY COM QUORUM: vivos=%s quorum=%s lider=actuator-%s",
                    sorted(alive),
                    self.quorum,
                    self.leader_id,
                )
            self.checkpoint_state()

    def publish_heartbeat_loop(self) -> None:
        while True:
            envelope = Envelope(
                kind="heartbeat",
                node_id=self.node_id,
                lamport=self.clock.tick(),
                payload={"actuator_id": self.actuator_id, "total": self.total_actuators},
            )
            self.control_broker.publish(CONTROL_EXCHANGE, "control.heartbeat", envelope.to_bytes())
            time.sleep(2)

    def election_loop(self) -> None:
        while True:
            self.heartbeats[self.actuator_id] = time.time()
            self.elect_leader()
            time.sleep(1)

    def processing_loop(self) -> None:
        while True:
            if self.leader_id == self.actuator_id and not self.safe_mode:
                self.process_ready_telemetry()
            time.sleep(0.5)

    def on_control(self, _routing_key: str, body: bytes) -> None:
        envelope = Envelope.from_bytes(body)
        self.clock.observe(envelope.lamport)
        if envelope.kind == "heartbeat":
            peer_id = int(envelope.payload["actuator_id"])
            self.heartbeats[peer_id] = time.time()
            self.elect_leader()

    def on_traffic(self, _routing_key: str, body: bytes) -> None:
        envelope = Envelope.from_bytes(body)
        self.clock.observe(envelope.lamport)
        if envelope.message_id in self.seen_messages:
            return
        self.seen_messages.add(envelope.message_id)
        sensor_id = str(envelope.payload["sensor_id"])
        with self.buffer_lock:
            heapq.heappush(self.buffer, (envelope.lamport, sensor_id, time.time(), envelope.payload, envelope))
            buffer_size = len(self.buffer)
        LOGGER.info(
            "RECEBIDO fisico_agora=%.3f sensor=%s seq=%s lamport=%s buffer=%s",
            time.time(),
            sensor_id,
            envelope.payload["sequence"],
            envelope.lamport,
            buffer_size,
        )

    def process_ready_telemetry(self) -> None:
        while True:
            with self.buffer_lock:
                if not self.buffer:
                    return
                lamport, sensor_id, received_at, payload, envelope = self.buffer[0]
                if time.time() - received_at < self.holdback_seconds:
                    return
                heapq.heappop(self.buffer)
            self.processed += 1
            self.phase = self.decide_phase(payload)
            self.checkpoint_state()
            LOGGER.info(
                "PROCESSADO_ORDEM_LOGICA #%s lider=actuator-%s chave=(%s,%s) sensor=%s seq=%s fase=%s fluxo=%s",
                self.processed,
                self.leader_id,
                lamport,
                sensor_id,
                sensor_id,
                payload["sequence"],
                self.phase,
                payload["vehicle_count"],
            )
            self.clock.observe(envelope.lamport)

    @staticmethod
    def decide_phase(payload: dict[str, Any]) -> str:
        if int(payload["vehicle_count"]) >= 55:
            return "GREEN_EXTENDED"
        if float(payload["avg_speed_kmh"]) < 15:
            return "YELLOW_ATTENTION"
        return "NORMAL_CYCLE"

    def run(self) -> None:
        configure_logging()
        self.broker.connect()
        self.control_broker.connect()
        self.broker.subscribe(TRAFFIC_EXCHANGE, ["traffic.telemetry"], self.on_traffic, queue_name=f"{self.node_id}.traffic")
        self.broker.subscribe(CONTROL_EXCHANGE, ["control.heartbeat"], self.on_control, queue_name=f"{self.node_id}.control")
        threading.Thread(target=self.publish_heartbeat_loop, daemon=True).start()
        threading.Thread(target=self.election_loop, daemon=True).start()
        threading.Thread(target=self.processing_loop, daemon=True).start()
        LOGGER.info(
            "atuador iniciado: id=%s quorum=%s checkpoint_processados=%s fase=%s",
            self.actuator_id,
            self.quorum,
            self.processed,
            self.phase,
        )
        self.broker.start_consuming()


if __name__ == "__main__":
    Actuator().run()
