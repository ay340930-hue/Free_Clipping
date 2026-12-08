
import os
import getpass
import bcrypt

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")

if not MONGO_URI:
    raise ValueError("MONGO_URI not found in .env")

client = MongoClient(MONGO_URI)
db = client["sample_mflix"]
users = db["users"]

email = input("Enter registered email: ").strip().lower()
new_password = getpass.getpass("Enter your NEW password: ")
confirm_password = getpass.getpass("Confirm new password: ")

if new_password != confirm_password:
    raise ValueError("Passwords do not match.")

if len(new_password) < 8:
    raise ValueError("Password must contain at least 8 characters.")

hashed_password = bcrypt.hashpw(
    new_password.encode("utf-8"),
    bcrypt.gensalt(rounds=12)
).decode("utf-8")

result = users.update_one(
    {"email": email},
    {
        "$set": {
            "name": "Anshika",
            "email": email,
            "password": hashed_password,
            "app": "free_clipping"
        }
    }
)

if result.matched_count:
    print("User updated successfully!")
    print("Password securely hashed with bcrypt.")
    print("Free Clipping account is ready for login.")
else:
    print("User not found. Check the email.")

client.close()
