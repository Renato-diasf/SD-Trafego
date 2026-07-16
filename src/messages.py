import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Envelope:
    kind: str
    node_id: str
    lamport: int
    payload: dict[str, Any]
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    sent_at_unix: float = field(default_factory=time.time)

    def to_bytes(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True).encode("utf-8")

    @staticmethod
    def from_bytes(body: bytes) -> "Envelope":
        data = json.loads(body.decode("utf-8"))
        return Envelope(**data)


class LamportClock:
    def __init__(self, initial: int = 0) -> None:
        self.value = initial

    def tick(self) -> int:
        self.value += 1
        return self.value

    def observe(self, remote_value: int) -> int:
        self.value = max(self.value, remote_value) + 1
        return self.value
