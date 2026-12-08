
import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

uri = os.getenv("MONGO_URI")

if not uri:
    print("MONGO_URI not found in .env")
    exit()

client = MongoClient(
    uri,
    serverSelectionTimeoutMS=30000,
    connectTimeoutMS=20000,
    socketTimeoutMS=20000
)

try:
    print("Testing MongoDB connection...")

    print("Ping:", client.admin.command("ping"))

    print("Server info:", client.admin.command("hello"))

    print("MongoDB connected successfully!")

except Exception as e:
    print("MongoDB connection failed:")
    print(repr(e))

finally:
    client.close()
