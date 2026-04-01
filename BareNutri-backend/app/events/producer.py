import json
from typing import Any
from app.config import settings
from app.utils.logger import logger


class EventProducer:
    """Kafka event producer. Requires aiokafka to be installed and Kafka running."""

    def __init__(self):
        self.bootstrap_servers = settings.KAFKA_BOOTSTRAP_SERVERS
        self._producer = None

    async def start(self):
        try:
            from aiokafka import AIOKafkaProducer
            self._producer = AIOKafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
            await self._producer.start()
        except Exception as e:
            logger.warning(f"Kafka producer not available: {e}")

    async def stop(self):
        if self._producer:
            await self._producer.stop()

    async def publish(self, topic: str, payload: Any) -> None:
        try:
            if not self._producer:
                await self.start()
            if self._producer:
                await self._producer.send_and_wait(topic, payload)
                logger.info(f"Event published to {topic}: {payload}")
        except Exception as e:
            logger.error(f"Failed to publish event to {topic}: {e}")
            # Fail silently — don't break the main flow
