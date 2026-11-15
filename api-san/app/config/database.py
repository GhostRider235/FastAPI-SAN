import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "social_action_network")

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client[DB_NAME]

fundaciones = db["fundaciones"]
proyectos = db["proyectos"]
usuarios = db["usuarios"]
voluntarios = db["voluntarios"]
donaciones = db["donaciones"]
horas = db["horas"]
recargas = db["recargas"]
