import os
import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_HOST = os.getenv("REDIS_HOST","localhost")
REDIS_DB = int(os.getenv("REDIS_DB",0))
REDIS_PORT = int(os.getenv("REDIS_PORT",6379))

redis_client = redis.Redis(host=REDIS_HOST,db=REDIS_DB,port=REDIS_PORT,decode_responses=True)
#redis_client = redis.Redis(host="localhost",port=6379,db=0,decode_responses=True)