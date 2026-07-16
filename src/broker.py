import logging
import time
from collections.abc import Callable

import pika

from src.config import CONTROL_EXCHANGE, RABBITMQ_HOST, RABBITMQ_PORT, TIME_EXCHANGE, TRAFFIC_EXCHANGE

LOGGER = logging.getLogger(__name__)


class Broker:
    def __init__(self) -> None:
        self.connection: pika.BlockingConnection | None = None
        self.channel: pika.adapters.blocking_connection.BlockingChannel | None = None

    def connect(self) -> None:
        while True:
            try:
                params = pika.ConnectionParameters(
                    host=RABBITMQ_HOST,
                    port=RABBITMQ_PORT,
                    heartbeat=10,
                    blocked_connection_timeout=5,
                    connection_attempts=3,
                    retry_delay=2,
                )
                self.connection = pika.BlockingConnection(params)
                self.channel = self.connection.channel()
                self.channel.exchange_declare(TRAFFIC_EXCHANGE, "topic", durable=True)
                self.channel.exchange_declare(CONTROL_EXCHANGE, "topic", durable=True)
                self.channel.exchange_declare(TIME_EXCHANGE, "topic", durable=True)
                LOGGER.info("connected to RabbitMQ at %s:%s", RABBITMQ_HOST, RABBITMQ_PORT)
                return
            except (pika.exceptions.AMQPConnectionError, ConnectionRefusedError, TimeoutError) as exc:
                LOGGER.warning("broker unavailable: %s; retrying", exc)
                time.sleep(3)

    def publish(self, exchange: str, routing_key: str, body: bytes) -> None:
        if self.channel is None or self.connection is None or self.connection.is_closed:
            self.connect()
        assert self.channel is not None
        self.channel.basic_publish(
            exchange=exchange,
            routing_key=routing_key,
            body=body,
            properties=pika.BasicProperties(delivery_mode=2),
        )

    def subscribe(
        self,
        exchange: str,
        routing_keys: list[str],
        callback: Callable[[str, bytes], None],
        queue_name: str = "",
    ) -> str:
        if self.channel is None:
            self.connect()
        assert self.channel is not None
        result = self.channel.queue_declare(queue=queue_name, exclusive=not queue_name, durable=bool(queue_name))
        queue = result.method.queue
        for routing_key in routing_keys:
            self.channel.queue_bind(exchange=exchange, queue=queue, routing_key=routing_key)

        def wrapped(_channel, method, _properties, body: bytes) -> None:
            callback(method.routing_key, body)

        self.channel.basic_consume(queue=queue, on_message_callback=wrapped, auto_ack=True)
        return queue

    def start_consuming(self) -> None:
        assert self.channel is not None
        while True:
            try:
                self.channel.start_consuming()
            except (pika.exceptions.AMQPError, ConnectionError, TimeoutError) as exc:
                LOGGER.warning("consumer interrupted: %s; reconnecting", exc)
                self.connect()
