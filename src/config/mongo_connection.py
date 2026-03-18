import os

from pymongo import MongoClient


def get_mongo_connection():
  client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/"))
  db = client[os.getenv("MONGO_DB", "enlaces")]
  return db