import json
import asyncio
from app.config import settings
from app.utils.logger import logger
from app.events.topics import KafkaTopics


async def consume_notification_events():
    """Consume notification Kafka events."""
    try:
        from aiokafka import AIOKafkaConsumer

        consumer = AIOKafkaConsumer(
            KafkaTopics.NOTIFICATION_EMAIL,
            KafkaTopics.NOTIFICATION_SMS,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id="notification-consumer-group",
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
        )
        await consumer.start()
        logger.info("Notification consumer started")

        try:
            async for msg in consumer:
                await handle_notification(msg.topic, msg.value)
        finally:
            await consumer.stop()
    except Exception as e:
        logger.error(f"Notification consumer error: {e}")


async def handle_notification(topic: str, payload: dict):
    if topic == KafkaTopics.NOTIFICATION_EMAIL:
        logger.info(f"Sending email to: {payload.get('to')}")
        # TODO: Call email service
    elif topic == KafkaTopics.NOTIFICATION_SMS:
        logger.info(f"Sending SMS to: {payload.get('phone')}")
        # TODO: Call SMS provider
