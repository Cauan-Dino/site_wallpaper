from kafka import KafkaProducer
import os
from dotenv import load_dotenv
import json

load_dotenv()

KAFKA_SERVER = os.getenv('KAFKA_SERVER')

producer = None

def get_producer():
    global producer

    if producer is None:
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_SERVER,
            value_serializer=lambda v: json.dumps(v).encode('utf-8')
        )

    return producer

def enviar_tarefa(topic: str, dict_info: dict):
    prod = get_producer()
    prod.send(topic,dict_info)
    prod.flush()