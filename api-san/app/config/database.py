import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()  # lee el archivo .env

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "social_action_network")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]  # usa "db" en los modelos/controladores: db["donaciones"]
