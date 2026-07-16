import asyncio
import json
import logging
import random
from pathlib import Path

from src.config import env, env_int
from src.logging_setup import configure_logging

LOGGER = logging.getLogger(__name__)
CONFIG_PATH = Path("/chaos/config.json")


def load_config() -> dict[str, float]:
    default = {"delay_ms": 0.0, "jitter_ms": 0.0, "loss_percent": 0.0}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {**default, **data}
    except (OSError, json.JSONDecodeError):
        return default


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, direction: str) -> None:
    try:
        while True:
            chunk = await reader.read(4096)
            if not chunk:
                break
            config = load_config()
            if random.random() * 100 < float(config["loss_percent"]):
                LOGGER.warning("proxy descartou pacote direcao=%s bytes=%s", direction, len(chunk))
                continue
            delay = float(config["delay_ms"]) + random.uniform(0.0, float(config["jitter_ms"]))
            if delay > 0:
                await asyncio.sleep(delay / 1000.0)
            writer.write(chunk)
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        writer.close()
        await writer.wait_closed()


async def handle_client(client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter) -> None:
    target_host = env("PROXY_TARGET_HOST", "rabbitmq")
    target_port = env_int("PROXY_TARGET_PORT", 5672)
    peer = client_writer.get_extra_info("peername")
    for attempt in range(1, 6):
        try:
            server_reader, server_writer = await asyncio.open_connection(target_host, target_port)
            break
        except ConnectionRefusedError:
            if attempt == 5:
                LOGGER.warning("proxy sem destino para cliente=%s; fechando conexao", peer)
                client_writer.close()
                await client_writer.wait_closed()
                return
            await asyncio.sleep(0.5)
    LOGGER.info("proxy abriu conexao cliente=%s destino=%s:%s", peer, target_host, target_port)
    await asyncio.gather(
        pipe(client_reader, server_writer, "cliente->broker"),
        pipe(server_reader, client_writer, "broker->cliente"),
    )


async def main() -> None:
    configure_logging()
    listen_port = env_int("PROXY_LISTEN_PORT", 5672)
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(load_config()), encoding="utf-8")
    server = await asyncio.start_server(handle_client, "0.0.0.0", listen_port)
    LOGGER.info("chaos proxy ouvindo em 0.0.0.0:%s", listen_port)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
