from celery import Celery
import os
from dotenv import load_dotenv

load_dotenv()

REDIS_HOST = os.getenv("REDIS_HOST","REDIS")
REDIS_PORT = os.getenv("REDIS_PORT","6379")
REDIS_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/0"

celery_app = Celery(        
    'tarefas_livros',
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        'celery_app.tasks.tasks_enviar_email',
        'celery_app.tasks.task_enviar_wallpaper_pro_site'
    ]
)

celery_app.conf.update(
    task_track_started=True,
    result_expires=3600,
    result_persistent=True,
    task_serializer='json',
    result_serializer='json',
    accept_content=['json']
)