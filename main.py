
import os
import secrets
import shutil
import bcrypt
import razorpay

from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv
from pymongo import MongoClient
from bson import ObjectId

from itsdangerous import (
    URLSafeTimedSerializer,
    BadSignature,
    SignatureExpired
)

from fastapi import (
    FastAPI,
    HTTPException,
    Response,
    Request,
    Depends,
    File,
    Form,
    UploadFile
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from scripts.pipeline import run_pipeline


# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

app = FastAPI(title="Free Clipping API")

BASE_DIR = Path(__file__).resolve().parent

FINAL_DIR = BASE_DIR / "final_clips"
FINAL_DIR.mkdir(parents=True, exist_ok=True)

TEMP_DIR = BASE_DIR / "temp_work"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_MB = max(1, int(os.getenv("MAX_UPLOAD_MB", "500")))
ALLOWED_UPLOAD_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}


# ==========================================
# 2. ENVIRONMENT VARIABLES
# ==========================================

load_dotenv(BASE_DIR / ".env", override=True)

MONGO_URI = os.getenv("MONGO_URI")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "FreeClipping")

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from .env")

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()

if COOKIE_SAMESITE not in ("lax", "strict", "none"):
    raise RuntimeError("Invalid COOKIE_SAMESITE value.")

if COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise RuntimeError("COOKIE_SECURE must be true when COOKIE_SAMESITE is none.")

COOKIE_NAME = "freeclipping_session"

serializer = URLSafeTimedSerializer(
    SECRET_KEY,
    salt="free-clipping-auth"
)

SESSION_MAX_AGE = 7 * 24 * 60 * 60


# ==========================================
# 3. RAZORPAY CONFIGURATION
# ==========================================

RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

razorpay_client = None

if RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET:
    razorpay_client = razorpay.Client(
        auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
    )
    print("Razorpay initialized successfully!")
else:
    print("WARNING: Razorpay credentials missing.")


# ==========================================
# 4. MONGODB CONNECTION
# ==========================================

mongo_client = None
db = None

users_collection = None
payments_collection = None
clips_collection = None

if MONGO_URI:
    try:
        mongo_client = MongoClient(
            MONGO_URI,
            serverSelectionTimeoutMS=5000
        )

        mongo_client.admin.command("ping")

        db = mongo_client[MONGO_DB_NAME]

        users_collection = db["users"]
        payments_collection = db["payments"]
        clips_collection = db["clips"]

        # One clip record belongs to one authenticated user.
        clips_collection.create_index(
            [("user_id", 1), ("created_at", -1)]
        )

        print("MongoDB connected successfully!")
        print("Database:", MONGO_DB_NAME)

    except Exception as error:
        print("MongoDB connection failed:", str(error))

        if mongo_client is not None:
            mongo_client.close()

        mongo_client = None
        db = None
        users_collection = None
        payments_collection = None
        clips_collection = None

else:
    print("WARNING: MONGO_URI not found in .env")


def check_database():
    if users_collection is None:
        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected."
        )


def check_payment_database():
    if users_collection is None or payments_collection is None:
        raise HTTPException(
            status_code=503,
            detail="Payment database is not available."
        )


def check_clips_database():
    if users_collection is None or clips_collection is None:
        raise HTTPException(
            status_code=503,
            detail="Clip history database is not available."
        )


# ==========================================
# 5. CORS CONFIGURATION
# ==========================================


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://freeclipping.netlify.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==========================================
# 6. REQUEST MODELS
# ==========================================

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=72)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=72)


class GenerateRequest(BaseModel):
    url: str
    clipCount: int = Field(default=3, ge=1, le=10)
    aspectRatio: str = "9:16"
    captions: bool = True


class CreateOrderRequest(BaseModel):
    plan: str = Field(min_length=1, max_length=30)


class VerifyPaymentRequest(BaseModel):
    razorpay_order_id: str = Field(min_length=1)
    razorpay_payment_id: str = Field(min_length=1)
    razorpay_signature: str = Field(min_length=1)


# ==========================================
# 7. USER HELPER FUNCTIONS
# ==========================================

def clean_user(user):
    subscription = user.get(
        "subscription",
        {
            "plan": "free",
            "plan_name": "Free",
            "status": "active",
            "clips_limit": 10,
            "clips_used": 0
        }
    )

    return {
        "id": str(user["_id"]),
        "name": user.get("name", ""),
        "email": user.get("email", ""),
        "role": user.get("role", "customer"),
        "total_clips_generated": user.get("total_clips_generated", 0),
        "subscription": subscription
    }


def create_session(response: Response, user_id: str):
    token = serializer.dumps({"user_id": user_id})

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=SESSION_MAX_AGE,
        path="/"
    )


def get_current_user(request: Request):
    check_database()

    token = request.cookies.get(COOKIE_NAME)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Please login first."
        )

    try:
        data = serializer.loads(
            token,
            max_age=SESSION_MAX_AGE
        )

        user_id = data.get("user_id")

        if not user_id or not ObjectId.is_valid(user_id):
            raise HTTPException(
                status_code=401,
                detail="Invalid session."
            )

        user = users_collection.find_one({
            "_id": ObjectId(user_id)
        })

        if not user:
            raise HTTPException(
                status_code=401,
                detail="User not found."
            )

        return user

    except (BadSignature, SignatureExpired):
        raise HTTPException(
            status_code=401,
            detail="Session expired. Please login again."
        )


# ==========================================
# 8. CLIP QUOTA HELPER FUNCTIONS
# ==========================================

def reserve_clip_quota(user: dict, requested_count: int):

    if user.get("role") == "owner":
        return {
            "is_owner": True,
            "reserved": 0
        }

    subscription = user.get("subscription", {})

    if subscription.get("status") != "active":
        raise HTTPException(
            status_code=403,
            detail="Your subscription is not active."
        )

    expiry = subscription.get("expires_at")

    if expiry:
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        if expiry <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=403,
                detail="Your subscription has expired. Please renew it."
            )

    clips_limit = subscription.get("clips_limit", 10)

    if not isinstance(clips_limit, int) or clips_limit < 0:
        raise HTTPException(
            status_code=403,
            detail="Invalid clip limit configuration."
        )

    users_collection.update_one(
        {
            "_id": user["_id"],
            "subscription.clips_used": {"$exists": False}
        },
        {
            "$set": {
                "subscription.clips_used": 0
            }
        }
    )

    result = users_collection.update_one(
        {
            "_id": user["_id"],
            "subscription.status": "active",
            "subscription.clips_used": {
                "$lte": clips_limit - requested_count
            }
        },
        {
            "$inc": {
                "subscription.clips_used": requested_count
            }
        }
    )

    if result.modified_count != 1:

        latest_user = users_collection.find_one({
            "_id": user["_id"]
        })

        latest_subscription = (
            latest_user.get("subscription", {})
            if latest_user else {}
        )

        used = latest_subscription.get("clips_used", 0)
        remaining = max(0, clips_limit - used)

        raise HTTPException(
            status_code=403,
            detail=(
                f"Clip limit reached. You have {remaining} "
                "clips remaining in your plan."
            )
        )

    return {
        "is_owner": False,
        "reserved": requested_count
    }


def release_clip_quota(user_id: ObjectId, count: int):

    if count <= 0:
        return

    users_collection.update_one(
        {"_id": user_id},
        {
            "$inc": {
                "subscription.clips_used": -count
            }
        }
    )


# ==========================================
# 9. HOME AND HEALTH ROUTES
# ==========================================

@app.get("/")
def home():
    return {
        "message": "Free Clipping API is running!"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/health/database")
def database_health():

    check_database()

    try:
        mongo_client.admin.command("ping")

        return {
            "status": "connected",
            "database": MONGO_DB_NAME,
            "collections": ["users", "payments", "clips"]
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="MongoDB connection failed."
        )


# ==========================================
# 10. USER REGISTRATION
# ==========================================

@app.post("/api/auth/register", status_code=201)
def register_user(
    request: RegisterRequest,
    response: Response
):

    check_database()

    name = request.name.strip()
    email = request.email.strip().lower()
    password = request.password

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Name cannot be empty."
        )

    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid email address."
        )

    if users_collection.find_one({"email": email}):
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    hashed_password = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=12)
    ).decode("utf-8")

    user_data = {
        "name": name,
        "email": email,
        "password": hashed_password,
        "role": "customer",
        "total_clips_generated": 0,

        "subscription": {
            "plan": "free",
            "plan_name": "Free",
            "status": "active",
            "clips_limit": 10,
            "clips_used": 0
        },

        "created_at": datetime.now(timezone.utc)
    }

    result = users_collection.insert_one(user_data)

    new_user = users_collection.find_one({
        "_id": result.inserted_id
    })

    create_session(response, str(result.inserted_id))

    return {
        "success": True,
        "message": "Registration successful!",
        "user": clean_user(new_user)
    }


# ==========================================
# 11. USER LOGIN
# ==========================================

@app.post("/api/auth/login")
def login_user(
    request: LoginRequest,
    response: Response
):

    check_database()

    email = request.email.strip().lower()
    password = request.password

    user = users_collection.find_one({"email": email})

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    stored_password = user.get("password", "")

    if not isinstance(stored_password, str):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    if stored_password.startswith(("$2a$", "$2b$", "$2y$")):

        try:
            password_valid = bcrypt.checkpw(
                password.encode("utf-8"),
                stored_password.encode("utf-8")
            )
        except (ValueError, TypeError):
            password_valid = False

    else:

        password_valid = secrets.compare_digest(
            password,
            stored_password
        )

        if password_valid:

            new_hash = bcrypt.hashpw(
                password.encode("utf-8"),
                bcrypt.gensalt(rounds=12)
            ).decode("utf-8")

            users_collection.update_one(
                {"_id": user["_id"]},
                {"$set": {"password": new_hash}}
            )

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    create_session(response, str(user["_id"]))

    updated_user = users_collection.find_one({
        "_id": user["_id"]
    })

    return {
        "success": True,
        "message": "Login successful!",
        "user": clean_user(updated_user)
    }


# ==========================================
# 12. CURRENT USER PROFILE
# ==========================================

@app.get("/api/auth/me")
def get_profile(user: dict = Depends(get_current_user)):

    return {
        "success": True,
        "user": clean_user(user)
    }


# ==========================================
# 13. CLIP USAGE DASHBOARD
# ==========================================

@app.get("/api/usage")
def get_clip_usage(user: dict = Depends(get_current_user)):

    subscription = user.get("subscription") or {}
    is_owner = user.get("role") == "owner"

    total_generated = int(
        user.get("total_clips_generated", 0) or 0
    )

    clips_used = int(
        subscription.get("clips_used", 0) or 0
    )

    stored_limit = subscription.get("clips_limit", 10)

    expiry = subscription.get("expires_at")
    now = datetime.now(timezone.utc)

    if expiry and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    subscription_active = subscription.get("status") == "active"

    if expiry and expiry <= now:
        subscription_active = False

    if is_owner:
        clips_limit = None
        clips_remaining = None
        usage_percentage = 0

    else:

        try:
            clips_limit = max(0, int(stored_limit))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=500,
                detail="Invalid clip limit in your subscription."
            )

        clips_remaining = max(0, clips_limit - clips_used)

        usage_percentage = (
            min(100, round((clips_used / clips_limit) * 100))
            if clips_limit > 0 else 100
        )

    return {
        "success": True,
        "usage": {
            "role": user.get("role", "customer"),
            "plan": subscription.get("plan", "free"),
            "plan_name": subscription.get("plan_name", "Free"),
            "subscription_status": subscription.get("status", "active"),
            "subscription_active": subscription_active,
            "total_clips_generated": total_generated,
            "clips_limit": clips_limit,
            "clips_used": clips_used,
            "clips_remaining": clips_remaining,
            "usage_percentage": usage_percentage,
            "unlimited": is_owner,
            "expires_at": expiry.isoformat() if expiry else None
        }
    }


# ==========================================
# 14. USER LOGOUT
# ==========================================

@app.post("/api/auth/logout")
def logout_user(response: Response):

    response.delete_cookie(
        key=COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/"
    )

    return {
        "success": True,
        "message": "Logged out successfully."
    }


# ==========================================
# 15. RAZORPAY CREATE ORDER
# ==========================================

@app.post("/api/payment/create-order")
def create_payment_order(
    request: CreateOrderRequest,
    user: dict = Depends(get_current_user)
):

    if razorpay_client is None:
        raise HTTPException(
            status_code=503,
            detail="Payment gateway is not configured."
        )

    check_payment_database()

    if user.get("role") == "owner":
        raise HTTPException(
            status_code=403,
            detail="Owner accounts have unlimited free access."
        )

    plans = {
        "creator": {
            "amount": 29900,
            "name": "Creator",
            "clips_limit": 100
        },
        "pro": {
            "amount": 69900,
            "name": "Pro Creator",
            "clips_limit": 300
        }
    }

    selected_plan = request.plan.strip().lower()

    if selected_plan not in plans:
        raise HTTPException(
            status_code=400,
            detail="Invalid subscription plan."
        )

    plan = plans[selected_plan]

    order_data = {
        "amount": plan["amount"],
        "currency": "INR",
        "receipt": "fc_" + secrets.token_hex(10),
        "notes": {
            "user_id": str(user["_id"]),
            "plan": selected_plan
        }
    }

    try:

        order = razorpay_client.order.create(data=order_data)

        payments_collection.insert_one({
            "user_id": user["_id"],
            "plan": selected_plan,
            "plan_name": plan["name"],
            "razorpay_order_id": order["id"],
            "amount": plan["amount"],
            "currency": "INR",
            "status": "created",
            "created_at": datetime.now(timezone.utc)
        })

        return {
            "success": True,
            "message": "Payment order created.",
            "key_id": RAZORPAY_KEY_ID,
            "order_id": order["id"],
            "amount": order["amount"],
            "currency": order["currency"],
            "plan": selected_plan,
            "plan_name": plan["name"]
        }

    except Exception as error:

        print("Razorpay order creation failed:", str(error))

        raise HTTPException(
            status_code=502,
            detail="Unable to create payment order."
        )


# ==========================================
# 16. RAZORPAY PAYMENT VERIFICATION
# ==========================================

@app.post("/api/payment/verify")
def verify_payment(
    request: VerifyPaymentRequest,
    user: dict = Depends(get_current_user)
):
    if razorpay_client is None:
        raise HTTPException(
            status_code=503,
            detail="Payment gateway is not configured."
        )

    check_payment_database()

    payment_record = payments_collection.find_one({
        "razorpay_order_id": request.razorpay_order_id,
        "user_id": user["_id"]
    })

    if not payment_record:
        raise HTTPException(
            status_code=404,
            detail="Payment order not found."
        )

    # Always verify the signature, including retries for an already-paid order.
    try:
        razorpay_client.utility.verify_payment_signature({
            "razorpay_order_id": request.razorpay_order_id,
            "razorpay_payment_id": request.razorpay_payment_id,
            "razorpay_signature": request.razorpay_signature
        })

        razorpay_payment = razorpay_client.payment.fetch(
            request.razorpay_payment_id
        )

        if razorpay_payment.get("order_id") != request.razorpay_order_id:
            raise HTTPException(
                status_code=400,
                detail="Payment does not match this order."
            )

        if razorpay_payment.get("amount") != payment_record["amount"]:
            raise HTTPException(
                status_code=400,
                detail="Payment amount does not match the order."
            )

        if razorpay_payment.get("currency") != "INR":
            raise HTTPException(
                status_code=400,
                detail="Invalid payment currency."
            )

        payment_status = razorpay_payment.get("status")

        if payment_status == "authorized":
            razorpay_client.payment.capture(
                request.razorpay_payment_id,
                payment_record["amount"]
            )

            razorpay_payment = razorpay_client.payment.fetch(
                request.razorpay_payment_id
            )
            payment_status = razorpay_payment.get("status")

        if payment_status != "captured":
            raise HTTPException(
                status_code=400,
                detail="Payment has not been captured successfully."
            )

        # A previously paid order can now safely have its missing signature
        # saved after the signature has been verified again.
        if payment_record.get("status") == "paid":
            if (
                payment_record.get("razorpay_payment_id")
                != request.razorpay_payment_id
            ):
                raise HTTPException(
                    status_code=409,
                    detail="This order has already been paid with another payment."
                )

            payments_collection.update_one(
                {
                    "_id": payment_record["_id"],
                    "user_id": user["_id"],
                    "status": "paid",
                    "razorpay_payment_id": request.razorpay_payment_id
                },
                {
                    "$set": {
                        "razorpay_signature": request.razorpay_signature
                    }
                }
            )

            return {
                "success": True,
                "message": "Payment was already verified. Signature saved.",
                "plan": payment_record.get("plan"),
                "plan_name": payment_record.get("plan_name")
            }

        plan_details = {
            "creator": {
                "name": "Creator",
                "clips_limit": 100
            },
            "pro": {
                "name": "Pro Creator",
                "clips_limit": 300
            }
        }

        selected_plan = payment_record["plan"]

        if selected_plan not in plan_details:
            raise HTTPException(
                status_code=400,
                detail="Invalid plan in payment record."
            )

        plan = plan_details[selected_plan]

        now = datetime.now(timezone.utc)
        expiry = now + timedelta(days=30)

        # Save the verified signature together with the payment details.
        payment_update = payments_collection.update_one(
            {
                "_id": payment_record["_id"],
                "user_id": user["_id"],
                "status": "created"
            },
            {
                "$set": {
                    "status": "paid",
                    "razorpay_payment_id": request.razorpay_payment_id,
                    "razorpay_signature": request.razorpay_signature,
                    "paid_at": now
                }
            }
        )

        if payment_update.modified_count != 1:
            latest_record = payments_collection.find_one({
                "_id": payment_record["_id"],
                "user_id": user["_id"]
            })

            if (
                latest_record
                and latest_record.get("status") == "paid"
                and latest_record.get("razorpay_payment_id")
                == request.razorpay_payment_id
            ):
                # Ensure the signature is stored on a successful retry.
                payments_collection.update_one(
                    {
                        "_id": latest_record["_id"],
                        "user_id": user["_id"],
                        "status": "paid",
                        "razorpay_payment_id": request.razorpay_payment_id
                    },
                    {
                        "$set": {
                            "razorpay_signature": request.razorpay_signature
                        }
                    }
                )

                return {
                    "success": True,
                    "message": "Payment was already verified. Signature saved.",
                    "plan": selected_plan,
                    "plan_name": plan["name"]
                }

            raise HTTPException(
                status_code=409,
                detail="Payment order is already being processed or is not valid."
            )

        subscription_update = users_collection.update_one(
            {"_id": user["_id"]},
            {
                "$set": {
                    "subscription": {
                        "plan": selected_plan,
                        "plan_name": plan["name"],
                        "status": "active",
                        "clips_limit": plan["clips_limit"],
                        "clips_used": 0,
                        "started_at": now,
                        "expires_at": expiry
                    }
                }
            }
        )

        if subscription_update.matched_count != 1:
            print(
                "WARNING: Payment marked paid but subscription update failed:",
                str(user["_id"])
            )

            raise HTTPException(
                status_code=500,
                detail="Payment verified, but subscription activation needs support."
            )

        return {
            "success": True,
            "message": "Payment verified and subscription activated.",
            "plan": selected_plan,
            "plan_name": plan["name"],
            "clips_limit": plan["clips_limit"],
            "clips_used": 0,
            "expires_at": expiry.isoformat()
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Payment verification failed:", str(error))

        raise HTTPException(
            status_code=400,
            detail="Payment verification failed. Please contact support if money was deducted."
        )


# ==========================================
# 17. MY CLIPS - OWNERSHIP HELPER
# ==========================================

def get_owned_clip(clip_id: str, user: dict):

    check_clips_database()

    if not ObjectId.is_valid(clip_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid clip ID."
        )

    clip = clips_collection.find_one({
        "_id": ObjectId(clip_id),
        "user_id": user["_id"]
    })

    if not clip:
        raise HTTPException(
            status_code=404,
            detail="Clip not found."
        )

    filename = clip.get("filename", "")

    if not filename or Path(filename).name != filename:
        raise HTTPException(
            status_code=404,
            detail="Invalid saved video file."
        )

    file_path = (FINAL_DIR / filename).resolve()

    if file_path.parent != FINAL_DIR.resolve():
        raise HTTPException(
            status_code=400,
            detail="Invalid video path."
        )

    if not file_path.is_file() or file_path.suffix.lower() != ".mp4":
        raise HTTPException(
            status_code=404,
            detail="Video file is no longer available."
        )

    return clip, file_path


# ==========================================
# 18. MY CLIPS - LIST HISTORY
# ==========================================

@app.get("/api/clips/history")
def get_clip_history(
    user: dict = Depends(get_current_user)
):

    check_clips_database()

    saved_clips = clips_collection.find({
        "user_id": user["_id"]
    }).sort("created_at", -1)

    result = []

    for clip in saved_clips:

        clip_id = str(clip["_id"])

        result.append({
            "id": clip_id,
            "title": clip.get("title", "Generated clip"),
            "source_url": clip.get("source_url", ""),
            "duration": clip.get("duration", "—"),
            "startTime": clip.get("start_time"),
            "endTime": clip.get("end_time"),
            "created_at": (
                clip["created_at"].isoformat()
                if clip.get("created_at") else None
            ),
            "videoUrl": f"/api/clips/history/{clip_id}/watch",
            "downloadUrl": f"/api/clips/history/{clip_id}/download"
        })

    return {
        "success": True,
        "total": len(result),
        "clips": result
    }


# ==========================================
# 19. MY CLIPS - WATCH VIDEO
# ==========================================

@app.get("/api/clips/history/{clip_id}/watch")
def watch_saved_clip(
    clip_id: str,
    user: dict = Depends(get_current_user)
):

    clip, file_path = get_owned_clip(clip_id, user)

    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        content_disposition_type="inline"
    )


# ==========================================
# 20. MY CLIPS - DOWNLOAD VIDEO
# ==========================================

@app.get("/api/clips/history/{clip_id}/download")
def download_saved_clip(
    clip_id: str,
    user: dict = Depends(get_current_user)
):

    clip, file_path = get_owned_clip(clip_id, user)

    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        filename=file_path.name,
        content_disposition_type="attachment"
    )


# ==========================================
# 21. MY CLIPS - DELETE VIDEO
# ==========================================

@app.delete("/api/clips/history/{clip_id}")
def delete_saved_clip(
    clip_id: str,
    user: dict = Depends(get_current_user)
):

    clip, file_path = get_owned_clip(clip_id, user)

    result = clips_collection.delete_one({
        "_id": clip["_id"],
        "user_id": user["_id"]
    })

    if result.deleted_count != 1:
        raise HTTPException(
            status_code=404,
            detail="Clip was already deleted."
        )

    try:
        file_path.unlink(missing_ok=True)
    except OSError as error:
        print("Could not delete video file:", str(error))

    return {
        "success": True,
        "message": "Clip deleted successfully."
    }


# ==========================================
# 22. GENERATE VIDEO CLIPS (SHARED + ROUTES)
# ==========================================

def _execute_clip_generation(
    user: dict,
    source_input: str,
    source_url_record: str,
    source_title: str,
    clip_count: int,
    aspect_ratio: str,
    captions: bool
):
    check_clips_database()

    if aspect_ratio != "9:16":
        raise HTTPException(
            status_code=400,
            detail="Currently, only 9:16 vertical clips are supported."
        )

    if not captions:
        raise HTTPException(
            status_code=400,
            detail="Caption disabling is not supported yet."
        )

    reservation = reserve_clip_quota(
        user,
        clip_count
    )

    reserved_count = reservation["reserved"]
    is_owner = reservation["is_owner"]

    created_record_ids = []
    created_files = []

    try:

        print(
            f"Starting clipping for user {user['_id']}: {source_input}"
        )

        results = run_pipeline(
            url_or_path=source_input,
            count=clip_count,
            min_dur=25,
            max_dur=55,
            framing_mode="auto",
            fps=60,
            scan_duration=1200,
            cleanup=True
        )

        if not results:
            raise HTTPException(
                status_code=422,
                detail="No suitable clips were generated."
            )

        clips = []

        for index, clip in enumerate(results, start=1):

            source_filename = Path(clip["final_path"]).name
            source_path = FINAL_DIR / source_filename

            if not source_path.is_file():
                continue

            start = float(clip["start"])
            end = float(clip["end"])

            duration_seconds = max(0, int(end - start))

            minutes, seconds = divmod(duration_seconds, 60)

            duration = f"{minutes}:{seconds:02d}"

            # Store a separate user-owned copy.
            stored_filename = (
                f"{user['_id']}_{secrets.token_hex(12)}.mp4"
            )

            stored_path = FINAL_DIR / stored_filename

            shutil.copy2(source_path, stored_path)

            created_files.append(stored_path)

            now = datetime.now(timezone.utc)

            clip_record = {
                "user_id": user["_id"],
                "title": clip.get(
                    "clip_name",
                    f"Clip {index}"
                ),
                "source_url": source_url_record,
                "filename": stored_filename,
                "start_time": start,
                "end_time": end,
                "duration": duration,
                "created_at": now
            }

            insert_result = clips_collection.insert_one(clip_record)

            created_record_ids.append(insert_result.inserted_id)

            clip_id = str(insert_result.inserted_id)

            clips.append({
                "id": clip_id,
                "title": clip_record["title"],
                "startTime": start,
                "endTime": end,
                "duration": duration,
                "thumbnailUrl": None,
                "videoUrl": f"/api/clips/history/{clip_id}/watch",
                "downloadUrl": f"/api/clips/history/{clip_id}/download"
            })

        if not clips:
            raise HTTPException(
                status_code=422,
                detail="Generated video files could not be found."
            )

        if len(clips) > clip_count:
            raise HTTPException(
                status_code=500,
                detail="Pipeline returned more clips than requested."
            )

        if not is_owner:

            unused_count = reserved_count - len(clips)

            if unused_count > 0:
                release_clip_quota(
                    user["_id"],
                    unused_count
                )

            reserved_count = len(clips)

        total_update = users_collection.update_one(
            {"_id": user["_id"]},
            {
                "$inc": {
                    "total_clips_generated": len(clips)
                }
            }
        )

        if total_update.matched_count != 1:
            raise RuntimeError(
                "Could not update total generated clip count."
            )

        reserved_count = 0

        latest_user = users_collection.find_one({
            "_id": user["_id"]
        })

        latest_subscription = (
            latest_user.get("subscription", {})
            if latest_user else {}
        )

        return {
            "success": True,
            "source": {
                "title": source_title,
                "thumbnailUrl": None
            },
            "clips": clips,
            "usage": {
                "unlimited": is_owner,
                "total_clips_generated": (
                    latest_user.get("total_clips_generated", 0)
                    if latest_user else 0
                ),
                "clips_used": latest_subscription.get("clips_used", 0),
                "clips_limit": (
                    None if is_owner
                    else latest_subscription.get("clips_limit", 10)
                ),
                "clips_remaining": (
                    None if is_owner
                    else max(
                        0,
                        latest_subscription.get("clips_limit", 10)
                        - latest_subscription.get("clips_used", 0)
                    )
                )
            }
        }

    except HTTPException:

        if created_record_ids:
            clips_collection.delete_many({
                "_id": {"$in": created_record_ids},
                "user_id": user["_id"]
            })

        for saved_file in created_files:
            saved_file.unlink(missing_ok=True)

        if reserved_count > 0:
            release_clip_quota(user["_id"], reserved_count)

        raise

    except Exception as error:

        if created_record_ids:
            clips_collection.delete_many({
                "_id": {"$in": created_record_ids},
                "user_id": user["_id"]
            })

        for saved_file in created_files:
            saved_file.unlink(missing_ok=True)

        if reserved_count > 0:
            release_clip_quota(user["_id"], reserved_count)

        print("Clipping error:", str(error))

        raise HTTPException(
            status_code=500,
            detail=f"Video processing failed: {str(error)}"
        )


@app.post("/api/clips/generate")
def generate_clips(
    request: GenerateRequest,
    user: dict = Depends(get_current_user)
):

    check_clips_database()

    parsed_url = urlparse(request.url)

    if (
        parsed_url.scheme not in ["http", "https"]
        or not parsed_url.netloc
    ):
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid video URL."
        )

    return _execute_clip_generation(
        user=user,
        source_input=request.url,
        source_url_record=request.url,
        source_title="Processed video",
        clip_count=request.clipCount,
        aspect_ratio=request.aspectRatio,
        captions=request.captions
    )


@app.post("/api/clips/generate-upload")
async def generate_clips_from_upload(
    file: UploadFile = File(...),
    clipCount: int = Form(default=3, ge=1, le=10),
    aspectRatio: str = Form(default="9:16"),
    captions: bool = Form(default=True),
    user: dict = Depends(get_current_user)
):

    check_clips_database()

    if aspectRatio != "9:16":
        raise HTTPException(
            status_code=400,
            detail="Currently, only 9:16 vertical clips are supported."
        )

    if not captions:
        raise HTTPException(
            status_code=400,
            detail="Caption disabling is not supported yet."
        )

    original_name = Path(file.filename or "").name
    suffix = Path(original_name).suffix.lower()

    if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format. Please upload an MP4, MOV, MKV, or WEBM file."
        )

    upload_path = TEMP_DIR / f"upload_{user['_id']}_{secrets.token_hex(8)}{suffix}"
    max_bytes = MAX_UPLOAD_MB * 1024 * 1024
    total_bytes = 0

    try:
        with open(upload_path, "wb") as buffer:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Uploaded file exceeds the {MAX_UPLOAD_MB} MB limit."
                    )
                buffer.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded video file is empty."
            )

        return _execute_clip_generation(
            user=user,
            source_input=str(upload_path),
            source_url_record="",
            source_title=original_name or "Uploaded video",
            clip_count=clipCount,
            aspect_ratio=aspectRatio,
            captions=captions
        )

    finally:
        await file.close()
        upload_path.unlink(missing_ok=True)


# ==========================================
# 23. CLOSE MONGODB CONNECTION
# ==========================================

@app.on_event("shutdown")
def shutdown_db():

    if mongo_client is not None:
        mongo_client.close()
        print("MongoDB connection closed.")


# ==========================================
# 24. STARTUP INFORMATION
# ==========================================

print("Razorpay Key ID loaded:", bool(RAZORPAY_KEY_ID))
print("Razorpay Secret loaded:", bool(RAZORPAY_KEY_SECRET))

print(
    "Razorpay Test Mode:",
    RAZORPAY_KEY_ID.startswith("rzp_test_")
    if RAZORPAY_KEY_ID else False
)

print("Owner unlimited clip access: enabled")
print("All-time successful clip tracking: enabled")
print("My Clips history: enabled")
print("Usage endpoint: /api/usage")
print("Clip history endpoint: /api/clips/history")
