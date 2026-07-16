import os


def env(name: str, default: str) -> str:
    return os.getenv(name, default)


def env_int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def env_float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


RABBITMQ_HOST = env("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = env_int("RABBITMQ_PORT", 5672)
TRAFFIC_EXCHANGE = "sd.traffic"
CONTROL_EXCHANGE = "sd.control"
TIME_EXCHANGE = "sd.time"
