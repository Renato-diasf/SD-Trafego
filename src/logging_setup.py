import logging
import os
import sys


def configure_logging() -> None:
    node_id = os.getenv("NODE_ID", "node")
    logging.basicConfig(
        level=logging.INFO,
        format=f"%(asctime)s %(levelname)s [{node_id}] %(message)s",
        stream=sys.stdout,
    )
    logging.getLogger("pika").setLevel(logging.WARNING)
