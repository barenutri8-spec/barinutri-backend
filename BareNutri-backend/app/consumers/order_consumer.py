import json
import asyncio
from app.config import settings
from app.utils.logger import logger
from app.events.topics import KafkaTopics


async def consume_order_events():
    """Consume order-related Kafka events."""
    try:
        from aiokafka import AIOKafkaConsumer

        consumer = AIOKafkaConsumer(
            KafkaTopics.ORDER_CREATED,
            KafkaTopics.ORDER_CONFIRMED,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id="order-consumer-group",
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
        )
        await consumer.start()
        logger.info("Order consumer started")

        try:
            async for msg in consumer:
                logger.info(f"Order event received: topic={msg.topic}, value={msg.value}")
                await handle_order_event(msg.topic, msg.value)
        finally:
            await consumer.stop()
    except Exception as e:
        logger.error(f"Order consumer error: {e}")


async def handle_order_event(topic: str, payload: dict):
    if topic == KafkaTopics.ORDER_CREATED:
        logger.info(f"Processing new order: {payload.get('order_id')}")
        # TODO: Send confirmation email, update inventory
    elif topic == KafkaTopics.ORDER_CONFIRMED:
        logger.info(f"Order confirmed: {payload.get('order_id')}")
