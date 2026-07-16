import logging
import time

from src.broker import Broker
from src.config import TIME_EXCHANGE
from src.config import env
from src.logging_setup import configure_logging
from src.messages import Envelope, LamportClock

LOGGER = logging.getLogger(__name__)


class TimeCoordinator:
    def __init__(self) -> None:
        self.node_id = env("NODE_ID", "time-coordinator")
        self.clock = LamportClock()
        self.broker = Broker()

    def on_message(self, _routing_key: str, body: bytes) -> None:
        request = Envelope.from_bytes(body)
        self.clock.observe(request.lamport)
        response = Envelope(
            kind="time_response",
            node_id=self.node_id,
            lamport=self.clock.tick(),
            payload={
                "client_sent_at": request.payload["client_sent_at"],
                "server_time": time.time(),
                "request_id": request.message_id,
            },
        )
        self.broker.publish(TIME_EXCHANGE, f"time.response.{request.node_id}", response.to_bytes())
        LOGGER.info("respondeu sincronizacao para %s", request.node_id)

    def run(self) -> None:
        configure_logging()
        self.broker.connect()
        self.broker.subscribe(TIME_EXCHANGE, ["time.request"], self.on_message, queue_name="time-coordinator")
        LOGGER.info("coordenador de tempo ativo usando variacao do algoritmo de Cristian")
        self.broker.start_consuming()


if __name__ == "__main__":
    TimeCoordinator().run()
