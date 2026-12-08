
import hmac
import hashlib
import os
from dotenv import load_dotenv

load_dotenv()

KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

# Your Razorpay order and payment IDs
order_id = "order_U8KBWPOxs7lSBy"
payment_id = "pay_U8KBhiA461lk0O"

# Generate signature
message = f"{order_id}|{payment_id}"

signature = hmac.new(
    KEY_SECRET.encode("utf-8"),
    message.encode("utf-8"),
    hashlib.sha256
).hexdigest()

print("\nYour Razorpay Signature:")
print(signature)
