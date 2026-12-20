
import hashlib
import hmac
import ipaddress
import os
import secrets
import shutil
import threading
import bcrypt
import razorpay
import requests

from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError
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

from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from scripts.pipeline import run_pipeline


# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

app = FastAPI(title="Free Clipping API")
FREE_PLAN_CLIPS_LIMIT = 5

BASE_DIR = Path(__file__).resolve().parent

FINAL_DIR = BASE_DIR / "final_clips"
FINAL_DIR.mkdir(parents=True, exist_ok=True)

TEMP_DIR = BASE_DIR / "temp_work"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_MB = max(1, int(os.getenv("MAX_UPLOAD_MB", "500")))
ALLOWED_UPLOAD_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}

RATE_LIMIT_WINDOW_SECONDS = 15 * 60
REGISTER_MAX_ATTEMPTS = 3
LOGIN_MAX_FAILED_ATTEMPTS = 5
FALLBACK_BUCKET_COUNT = 1024
FALLBACK_GLOBAL_REG_MAX = 15
FALLBACK_GLOBAL_LOGIN_MAX = 25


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
TRUST_CF_CONNECTING_IP = (
    os.getenv("TRUST_CF_CONNECTING_IP", "false").strip().lower() == "true"
)
TURNSTILE_SECRET_KEY = (os.getenv("TURNSTILE_SECRET_KEY") or "").strip()
TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TURNSTILE_TIMEOUT_SECONDS = 10.0
TURNSTILE_REPLAY_TTL_SECONDS = 10 * 60
_TURNSTILE_DUMMY_TEST_SECRET = "1x0000000000000000000000000000000AA"

_raw_turnstile_hosts = os.getenv("TURNSTILE_ALLOWED_HOSTNAMES", "")
if _raw_turnstile_hosts.strip():
    TURNSTILE_ALLOWED_HOSTNAMES = {
        h.strip().lower() for h in _raw_turnstile_hosts.split(",") if h.strip()
    }
else:
    TURNSTILE_ALLOWED_HOSTNAMES = (
        {"free-clipping-frontend.onrender.com"}
        if COOKIE_SECURE
        else {"free-clipping-frontend.onrender.com", "localhost", "127.0.0.1", "testclient"}
    )
    if not COOKIE_SECURE and TURNSTILE_SECRET_KEY == _TURNSTILE_DUMMY_TEST_SECRET:
        TURNSTILE_ALLOWED_HOSTNAMES.add("example.com")

print("Cloudflare Turnstile configured:", bool(TURNSTILE_SECRET_KEY))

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
rate_limits_collection = None
security_events_collection = None
security_metrics_collection = None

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
        rate_limits_collection = db["rate_limits"]
        security_events_collection = db["security_events"]
        security_metrics_collection = db["security_metrics"]

        # One clip record belongs to one authenticated user.
        clips_collection.create_index(
            [("user_id", 1), ("created_at", -1)]
        )

        # Indexes for IP tracking, atomic TTL rate limits, and private security logs.
        users_collection.create_index("registration_ip")
        rate_limits_collection.create_index("key", unique=True)
        rate_limits_collection.create_index(
            "expires_at",
            expireAfterSeconds=0
        )
        security_events_collection.create_index([("created_at", -1)])
        security_events_collection.create_index([("ip", 1), ("created_at", -1)])
        security_events_collection.create_index([("event_type", 1), ("created_at", -1)])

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
        rate_limits_collection = None
        security_events_collection = None
        security_metrics_collection = None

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
        "https://freeclipping.netlify.app",
        "https://free-clipping-frontend.onrender.com"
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
    device_id: str | None = Field(default=None, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=72)
    device_id: str | None = Field(default=None, max_length=128)


class GenerateRequest(BaseModel):
    url: str
    clipCount: int = Field(default=3, ge=1, le=10)
    aspectRatio: str = "9:16"
    captions: bool = True
    turnstileToken: str | None = Field(default=None, max_length=4096)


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
    subscription = dict(user.get(
        "subscription",
        {
            "plan": "free",
            "plan_name": "Free",
            "status": "active",
            "clips_limit": FREE_PLAN_CLIPS_LIMIT,
            "clips_used": 0
        }
    ) or {})

    # Apply the current Free-plan limit to both new and existing Free users.
    if subscription.get("plan", "free") == "free":
        subscription["clips_limit"] = FREE_PLAN_CLIPS_LIMIT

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


def require_owner(user: dict = Depends(get_current_user)):
    if user.get("role") != "owner":
        raise HTTPException(
            status_code=403,
            detail="Owner access required."
        )
    return user


# ==========================================
# 7B. IP, RATE LIMIT & SECURITY HELPERS
# ==========================================

def _normalize_ip(raw_ip: str | None) -> str | None:
    if not raw_ip or not isinstance(raw_ip, str):
        return None
    candidate = raw_ip.strip()
    if not candidate:
        return None
    if candidate.startswith("["):
        bracket_end = candidate.find("]")
        if bracket_end == -1:
            return None
        remainder = candidate[bracket_end + 1:]
        if remainder:
            if not remainder.startswith(":") or not remainder[1:].isdigit():
                return None
            if int(remainder[1:]) > 65535:
                return None
        candidate = candidate[1:bracket_end]
    elif candidate.count(":") == 1 and "." in candidate:
        host_part, port_part = candidate.split(":", 1)
        if not port_part.isdigit() or int(port_part) > 65535:
            return None
        candidate = host_part
    try:
        ip_obj = ipaddress.ip_address(candidate)
    except ValueError:
        return None
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    if ip_obj.is_unspecified:
        return None
    return str(ip_obj)


def hash_device_id(device_id: str | None) -> str | None:
    if not device_id or not isinstance(device_id, str):
        return None
    cleaned = device_id.strip()
    if len(cleaned) < 8 or len(cleaned) > 128:
        return None
    if not cleaned.isascii() or not cleaned.isprintable() or any(ch.isspace() for ch in cleaned):
        return None
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        cleaned.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


def increment_security_metric(field_name: str, amount: int = 1):
    if security_metrics_collection is None:
        return
    try:
        security_metrics_collection.update_one(
            {"_id": "auth_totals"},
            {
                "$inc": {field_name: amount},
                "$set": {"updated_at": datetime.now(timezone.utc)}
            },
            upsert=True
        )
    except Exception as error:
        print("Security metric update error:", str(error))


def record_security_event(
    event_type: str,
    ip_address: str | None,
    severity: str = "medium",
    user_id: ObjectId | None = None,
    details: dict | None = None
):
    if security_events_collection is None:
        return
    try:
        event_doc = {
            "event_type": event_type,
            "ip": ip_address or "unknown",
            "severity": severity,
            "user_id": str(user_id) if user_id else None,
            "details": details or {},
            "created_at": datetime.now(timezone.utc)
        }
        security_events_collection.insert_one(event_doc)
    except Exception as error:
        print("Security event insert error:", str(error))


def extract_client_ip(request: Request) -> str | None:
    peer_raw = request.client.host if request.client else None
    peer_ip = _normalize_ip(peer_raw)

    if not TRUST_CF_CONNECTING_IP:
        return peer_ip

    if hasattr(request.headers, "getlist"):
        cf_values = [v for v in request.headers.getlist("cf-connecting-ip") if v and v.strip()]
        cf_raw = cf_values[0] if len(cf_values) == 1 else None
        multiple_headers = len(cf_values) > 1
    else:
        cf_raw = request.headers.get("cf-connecting-ip")
        multiple_headers = False

    cf_ip = _normalize_ip(cf_raw) if not multiple_headers else None
    if cf_ip:
        return cf_ip

    # When proxy header trust is enabled on Render, never silently fall back
    # to the shared proxy TCP peer as if it were a unique visitor IP.
    increment_security_metric("missing_cf_connecting_ip_count")
    record_security_event(
        event_type="missing_or_invalid_cf_connecting_ip",
        ip_address="unverified_proxy",
        severity="medium",
        details={
            "header_present": bool((cf_raw and cf_raw.strip()) or multiple_headers),
            "multiple_headers": multiple_headers,
            "peer_ip_present": bool(peer_ip),
        },
    )
    print(
        "WARNING: TRUST_CF_CONNECTING_IP is enabled, "
        "but CF-Connecting-IP is missing or invalid."
    )
    return None


def _fallback_bucket_id(seed: str) -> str:
    digest = hmac.new(
        SECRET_KEY.encode("utf-8"),
        seed.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    bucket_num = int(digest[:8], 16) % FALLBACK_BUCKET_COUNT
    return f"b{bucket_num:04d}"


def build_rate_limit_key(
    scope: str,
    ip_address: str | None,
    fallback_seed: str | None = None
) -> tuple[str, str]:
    if ip_address:
        return f"{scope}:{ip_address}", ip_address
    bucket = _fallback_bucket_id(fallback_seed) if fallback_seed else "anon"
    return f"{scope}_fallback:{bucket}", "unverified_proxy"


def _require_rate_limit_collection():
    if rate_limits_collection is None:
        raise HTTPException(
            status_code=503,
            detail="Authentication rate-limit service is temporarily unavailable. Please try again shortly."
        )
    return rate_limits_collection


def get_rate_limit_count(rate_key: str) -> int:
    collection = _require_rate_limit_collection()
    now = datetime.now(timezone.utc)
    try:
        doc = collection.find_one({
            "key": rate_key,
            "expires_at": {"$gt": now}
        })
        return int(doc.get("count", 0)) if doc else 0
    except PyMongoError as error:
        print("Rate-limit read error:", type(error).__name__)
        raise HTTPException(
            status_code=503,
            detail="Authentication rate-limit service is temporarily unavailable. Please try again shortly."
        )


def consume_rate_limit_attempt(
    rate_key: str,
    scope: str,
    ip_label: str,
    window_seconds: int = RATE_LIMIT_WINDOW_SECONDS
) -> int:
    collection = _require_rate_limit_collection()

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=window_seconds)

    try:
        # Clear expired window explicitly in case MongoDB's background TTL monitor has not run yet.
        collection.delete_one({
            "key": rate_key,
            "expires_at": {"$lte": now}
        })

        for attempt in range(2):
            try:
                doc = collection.find_one_and_update(
                    {"key": rate_key},
                    {
                        "$inc": {"count": 1},
                        "$setOnInsert": {
                            "key": rate_key,
                            "scope": scope,
                            "ip": ip_label,
                            "window_start": now,
                            "expires_at": expires_at
                        }
                    },
                    upsert=True,
                    return_document=ReturnDocument.AFTER
                )
                return int(doc.get("count", 1)) if doc else 1
            except DuplicateKeyError:
                if attempt == 1:
                    raise
    except PyMongoError as error:
        print("Rate-limit write error:", type(error).__name__)
        raise HTTPException(
            status_code=503,
            detail="Authentication rate-limit service is temporarily unavailable. Please try again shortly."
        )
    return 1


def reset_rate_limit(rate_key: str):
    if rate_limits_collection is None:
        return
    try:
        rate_limits_collection.delete_one({"key": rate_key})
    except PyMongoError as error:
        print("Rate-limit reset warning:", type(error).__name__)


# ==========================================
# 7C. CLOUDFLARE TURNSTILE VERIFICATION
# ==========================================

_turnstile_memory_lock = threading.Lock()
_turnstile_memory_used: dict[str, datetime] = {}


def _hash_turnstile_token(token: str) -> str:
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        f"turnstile:{token}".encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


def _claim_turnstile_token(token: str) -> None:
    replay_key = f"turnstile_used:{_hash_turnstile_token(token)}"
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=TURNSTILE_REPLAY_TTL_SECONDS)

    if rate_limits_collection is not None:
        try:
            rate_limits_collection.delete_one({
                "key": replay_key,
                "expires_at": {"$lte": now}
            })
            rate_limits_collection.insert_one({
                "key": replay_key,
                "scope": "turnstile_used",
                "count": 1,
                "window_start": now,
                "expires_at": expires_at,
            })
            return
        except DuplicateKeyError:
            raise HTTPException(
                status_code=403,
                detail="Human verification failed. Please try again."
            )
        except PyMongoError as db_error:
            print("Turnstile replay-store error:", type(db_error).__name__)
            raise HTTPException(
                status_code=503,
                detail="Human verification is temporarily unavailable. Please try again later."
            )

    with _turnstile_memory_lock:
        expired_keys = [
            key for key, exp in _turnstile_memory_used.items()
            if exp <= now
        ]
        for key in expired_keys:
            _turnstile_memory_used.pop(key, None)

        if replay_key in _turnstile_memory_used:
            raise HTTPException(
                status_code=403,
                detail="Human verification failed. Please try again."
            )

        if len(_turnstile_memory_used) >= 4096:
            oldest_key = next(iter(_turnstile_memory_used))
            _turnstile_memory_used.pop(oldest_key, None)

        _turnstile_memory_used[replay_key] = expires_at


def verify_turnstile_token(
    token: str | None,
    remote_ip: str | None = None
) -> None:
    if not TURNSTILE_SECRET_KEY:
        print("Turnstile verification unavailable: TURNSTILE_SECRET_KEY is not configured.")
        raise HTTPException(
            status_code=503,
            detail="Human verification is temporarily unavailable. Please try again later."
        )

    cleaned_token = token.strip() if isinstance(token, str) else ""
    if (
        not cleaned_token
        or len(cleaned_token) > 4096
        or any(ch.isspace() for ch in cleaned_token)
    ):
        raise HTTPException(
            status_code=403,
            detail="Human verification failed. Please try again."
        )

    payload = {
        "secret": TURNSTILE_SECRET_KEY,
        "response": cleaned_token,
    }
    if remote_ip:
        payload["remoteip"] = remote_ip

    try:
        verify_response = requests.post(
            TURNSTILE_VERIFY_URL,
            data=payload,
            timeout=TURNSTILE_TIMEOUT_SECONDS,
        )
    except requests.Timeout:
        print("Turnstile verification timed out.")
        raise HTTPException(
            status_code=503,
            detail="Human verification is temporarily unavailable. Please try again later."
        )
    except requests.RequestException as req_error:
        print("Turnstile verification request failed:", type(req_error).__name__)
        raise HTTPException(
            status_code=503,
            detail="Human verification is temporarily unavailable. Please try again later."
        )

    if verify_response.status_code != 200:
        # Log only safe diagnostic metadata. Never log the response body, token, or secret.
        error_codes = []
        try:
            error_payload = verify_response.json()
            raw_error_codes = (
                error_payload.get("error-codes", [])
                if isinstance(error_payload, dict)
                else []
            )
            if isinstance(raw_error_codes, (list, tuple)):
                error_codes = [str(code)[:80] for code in raw_error_codes[:10]]
        except (ValueError, TypeError):
            pass

        cf_ray = verify_response.headers.get("cf-ray", "")
        print(
            "Turnstile verification HTTP error:",
            verify_response.status_code,
            "error_codes:", ",".join(error_codes) or "none",
            "cf_ray:", cf_ray[:100] or "none",
        )
        raise HTTPException(
            status_code=503,
            detail="Human verification is temporarily unavailable. Please try again later."
        )

    try:
        result = verify_response.json()
    except ValueError:
        print("Turnstile verification returned invalid JSON.")
        raise HTTPException(
            status_code=503,
            detail="Human verification is temporarily unavailable. Please try again later."
        )

    if not isinstance(result, dict):
        print("Turnstile verification returned unexpected payload type.")
        raise HTTPException(
            status_code=503,
            detail="Human verification is temporarily unavailable. Please try again later."
        )

    raw_error_codes = result.get("error-codes")
    if raw_error_codes is None:
        error_codes = []
    elif isinstance(raw_error_codes, (list, tuple)):
        error_codes = [str(code) for code in raw_error_codes]
    else:
        print("Turnstile verification returned invalid error-codes type.")
        raise HTTPException(
            status_code=503,
            detail="Human verification is temporarily unavailable. Please try again later."
        )

    if result.get("success") is not True:
        if any(
            code in error_codes
            for code in ("missing-input-secret", "invalid-input-secret", "internal-error")
        ):
            print("Turnstile verification server/service error:", ",".join(error_codes))
            raise HTTPException(
                status_code=503,
                detail="Human verification is temporarily unavailable. Please try again later."
            )

        if "timeout-or-duplicate" in error_codes:
            raise HTTPException(
                status_code=403,
                detail="Verification expired. Please verify again."
            )

        raise HTTPException(
            status_code=403,
            detail="Human verification failed. Please try again."
        )

    raw_hostname = result.get("hostname")
    verified_hostname = (
        raw_hostname.strip().lower()
        if isinstance(raw_hostname, str)
        else ""
    )
    if not verified_hostname or verified_hostname not in TURNSTILE_ALLOWED_HOSTNAMES:
        print(
            "Turnstile verification rejected hostname:",
            verified_hostname or ("invalid_type" if raw_hostname is not None else "missing")
        )
        raise HTTPException(
            status_code=403,
            detail="Human verification failed. Please try again."
        )

    # Claim the token only after Cloudflare confirms it, so temporary HTTP/service
    # failures do not consume a valid token. The atomic claim still prevents replay.
    _claim_turnstile_token(cleaned_token)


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

    clips_limit = subscription.get("clips_limit", FREE_PLAN_CLIPS_LIMIT)

    # Existing Free accounts may still have the old stored limit of 10.
    # Enforce the current limit without changing paid subscriptions.
    if subscription.get("plan", "free") == "free":
        clips_limit = FREE_PLAN_CLIPS_LIMIT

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
    request: Request,
    payload: RegisterRequest,
    response: Response
):

    check_database()

    client_ip = extract_client_ip(request)
    device_hash = hash_device_id(payload.device_id)
    user_agent = (request.headers.get("user-agent") or "").strip().lower()[:256]
    reg_fallback_seed = (
        f"dev:{device_hash}"
        if device_hash
        else (f"ua:{user_agent}" if user_agent else None)
    )
    reg_rate_key, reg_ip_label = build_rate_limit_key(
        "register",
        client_ip,
        reg_fallback_seed
    )

    increment_security_metric("total_registration_attempts")

    if client_ip is None and get_rate_limit_count("register_fallback:aggregate") >= FALLBACK_GLOBAL_REG_MAX:
        record_security_event(
            event_type="excessive_registration_attempts",
            ip_address="unverified_proxy",
            severity="high",
            details={
                "fallback_mode": True,
                "reason": "Unverified-IP registration aggregate cap reached"
            }
        )
        raise HTTPException(
            status_code=429,
            detail="Too many registration attempts without a verified client IP. Please try again in 15 minutes."
        )

    attempts = consume_rate_limit_attempt(
        reg_rate_key,
        "register",
        reg_ip_label,
        RATE_LIMIT_WINDOW_SECONDS
    )

    if attempts > REGISTER_MAX_ATTEMPTS:
        record_security_event(
            event_type="excessive_registration_attempts",
            ip_address=client_ip or "unverified_proxy",
            severity="high",
            details={
                "attempts_in_window": attempts,
                "fallback_mode": client_ip is None
            }
        )
        raise HTTPException(
            status_code=429,
            detail="Too many registration attempts from this IP. Please try again in 15 minutes."
        )

    if client_ip is None:
        agg_attempts = consume_rate_limit_attempt(
            "register_fallback:aggregate",
            "register_aggregate",
            "unverified_proxy",
            RATE_LIMIT_WINDOW_SECONDS
        )
        if agg_attempts > FALLBACK_GLOBAL_REG_MAX:
            record_security_event(
                event_type="excessive_registration_attempts",
                ip_address="unverified_proxy",
                severity="high",
                details={
                    "attempts_in_window": agg_attempts,
                    "fallback_mode": True
                }
            )
            raise HTTPException(
                status_code=429,
                detail="Too many registration attempts without a verified client IP. Please try again in 15 minutes."
            )

    name = payload.name.strip()
    email = payload.email.strip().lower()
    password = payload.password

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

    existing_same_ip = (
        users_collection.count_documents({"registration_ip": client_ip})
        if client_ip else 0
    )

    hashed_password = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=12)
    ).decode("utf-8")

    now = datetime.now(timezone.utc)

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
            "clips_limit": FREE_PLAN_CLIPS_LIMIT,
            "clips_used": 0
        },

        "registration_ip": client_ip,
        "registration_ip_recorded_at": now,
        "created_at": now
    }

    if device_hash:
        user_data["registration_device_hash"] = device_hash

    result = users_collection.insert_one(user_data)

    if client_ip and existing_same_ip >= 1:
        record_security_event(
            event_type="multiple_accounts_same_ip",
            ip_address=client_ip,
            severity="medium",
            user_id=result.inserted_id,
            details={
                "accounts_from_ip": existing_same_ip + 1,
                "device_signal_present": bool(device_hash)
            }
        )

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

def _handle_failed_login(
    login_rate_key: str,
    rate_ip_label: str,
    client_ip: str | None
):
    increment_security_metric("failed_login_attempts")
    failures = consume_rate_limit_attempt(
        login_rate_key,
        "login_fail",
        rate_ip_label,
        RATE_LIMIT_WINDOW_SECONDS
    )

    agg_failures = 0
    if client_ip is None:
        agg_failures = consume_rate_limit_attempt(
            "login_fail_fallback:aggregate",
            "login_fail_aggregate",
            "unverified_proxy",
            RATE_LIMIT_WINDOW_SECONDS
        )

    if failures > LOGIN_MAX_FAILED_ATTEMPTS or (
        client_ip is None and agg_failures > FALLBACK_GLOBAL_LOGIN_MAX
    ):
        record_security_event(
            event_type="login_rate_limited",
            ip_address=client_ip or "unverified_proxy",
            severity="high",
            details={
                "failed_attempts": failures,
                "fallback_mode": client_ip is None,
                "concurrent_limit": True
            }
        )
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Please try again in 15 minutes."
        )

    if failures == LOGIN_MAX_FAILED_ATTEMPTS:
        record_security_event(
            event_type="repeated_failed_logins",
            ip_address=client_ip or "unverified_proxy",
            severity="high",
            details={
                "failed_attempts": failures,
                "fallback_mode": client_ip is None
            }
        )

    raise HTTPException(
        status_code=401,
        detail="Invalid email or password."
    )


@app.post("/api/auth/login")
def login_user(
    request: Request,
    payload: LoginRequest,
    response: Response
):

    check_database()

    client_ip = extract_client_ip(request)
    device_hash = hash_device_id(payload.device_id)
    email = payload.email.strip().lower()
    password = payload.password

    login_rate_key, rate_ip_label = build_rate_limit_key(
        "login_fail",
        client_ip,
        f"acct:{email}"
    )

    fallback_agg_exceeded = (
        client_ip is None
        and get_rate_limit_count("login_fail_fallback:aggregate") >= FALLBACK_GLOBAL_LOGIN_MAX
    )
    if fallback_agg_exceeded or get_rate_limit_count(login_rate_key) >= LOGIN_MAX_FAILED_ATTEMPTS:
        record_security_event(
            event_type="login_rate_limited",
            ip_address=client_ip or "unverified_proxy",
            severity="high",
            details={
                "reason": "Too many failed login attempts within 15 minutes",
                "fallback_mode": client_ip is None,
                "aggregate_cap": fallback_agg_exceeded
            }
        )
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Please try again in 15 minutes."
        )

    user = users_collection.find_one({"email": email})

    if not user:
        _handle_failed_login(login_rate_key, rate_ip_label, client_ip)

    stored_password = user.get("password", "")

    if not isinstance(stored_password, str):
        _handle_failed_login(login_rate_key, rate_ip_label, client_ip)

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
        _handle_failed_login(login_rate_key, rate_ip_label, client_ip)

    # Failed-login counters expire naturally after the 15-minute TTL window.
    # Do not reset shared IP or fallback counters after successful login.

    now = datetime.now(timezone.utc)
    known_ips = {
        ip for ip in (user.get("last_login_ip"), user.get("registration_ip")) if ip
    }
    previous_device = (
        user.get("last_login_device_hash")
        or user.get("registration_device_hash")
    )
    ip_changed = bool(client_ip and known_ips and client_ip not in known_ips)
    device_changed = bool(device_hash and previous_device and device_hash != previous_device)

    if ip_changed or device_changed:
        record_security_event(
            event_type="unusual_login_activity",
            ip_address=client_ip,
            severity="medium" if device_changed else "low",
            user_id=user["_id"],
            details={
                "ip_changed": ip_changed,
                "device_changed": device_changed
            }
        )

    login_update = {
        "last_login_ip": client_ip,
        "last_login_at": now
    }
    if device_hash:
        login_update["last_login_device_hash"] = device_hash

    users_collection.update_one(
        {"_id": user["_id"]},
        {"$set": login_update}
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
# 12B. OWNER SECURITY MONITORING
# ==========================================

@app.get("/api/security/overview")
def get_security_overview(user: dict = Depends(require_owner)):

    if security_events_collection is None or security_metrics_collection is None:
        raise HTTPException(
            status_code=503,
            detail="Security monitoring database is not available."
        )

    metrics_doc = security_metrics_collection.find_one({"_id": "auth_totals"}) or {}

    total_registration_attempts = int(
        metrics_doc.get("total_registration_attempts", 0) or 0
    )
    failed_login_attempts = int(
        metrics_doc.get("failed_login_attempts", 0) or 0
    )
    missing_cf_connecting_ip_count = int(
        metrics_doc.get("missing_cf_connecting_ip_count", 0) or 0
    )
    suspicious_events_count = security_events_collection.count_documents({})

    recent_cursor = security_events_collection.find(
        {},
        {"event_type": 1, "ip": 1, "severity": 1, "details": 1, "created_at": 1}
    ).sort("created_at", -1).limit(25)

    recent_events = []
    for event in recent_cursor:
        created_at = event.get("created_at")
        recent_events.append({
            "id": str(event["_id"]),
            "event_type": event.get("event_type", "unknown"),
            "ip": event.get("ip", "unknown"),
            "severity": event.get("severity", "medium"),
            "details": event.get("details") or {},
            "created_at": created_at.isoformat() if created_at else None
        })

    suspicious_ip_pipeline = [
        {"$match": {"ip": {"$nin": [None, "", "unknown", "unverified_proxy"]}}},
        {
            "$group": {
                "_id": "$ip",
                "event_count": {"$sum": 1},
                "event_types": {"$addToSet": "$event_type"},
                "last_seen": {"$max": "$created_at"}
            }
        },
        {"$sort": {"last_seen": -1}},
        {"$limit": 20}
    ]

    suspicious_ips = []
    for item in security_events_collection.aggregate(suspicious_ip_pipeline):
        last_seen = item.get("last_seen")
        suspicious_ips.append({
            "ip": item["_id"],
            "event_count": int(item.get("event_count", 0)),
            "event_types": sorted(item.get("event_types") or []),
            "last_seen": last_seen.isoformat() if last_seen else None
        })

    return {
        "success": True,
        "security": {
            "total_registration_attempts": total_registration_attempts,
            "failed_login_attempts": failed_login_attempts,
            "missing_cf_connecting_ip_count": missing_cf_connecting_ip_count,
            "suspicious_events_count": suspicious_events_count,
            "suspicious_ips": suspicious_ips,
            "recent_events": recent_events
        }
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

    stored_limit = subscription.get("clips_limit", FREE_PLAN_CLIPS_LIMIT)

    # Make the dashboard show the current limit for existing Free accounts too.
    if subscription.get("plan", "free") == "free":
        stored_limit = FREE_PLAN_CLIPS_LIMIT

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
            "duration": clip.get("duration", "N/A"),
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

def _rollback_generation_changes(
    user_id,
    created_record_ids: list,
    created_files: list,
    reserved_count: int,
    total_incremented: int
):
    if created_record_ids:
        try:
            clips_collection.delete_many({
                "_id": {"$in": created_record_ids},
                "user_id": user_id
            })
        except Exception as cleanup_error:
            print(f"Warning: Clip rollback delete failed ({type(cleanup_error).__name__}).")

    for saved_file in created_files:
        try:
            saved_file.unlink(missing_ok=True)
        except OSError as cleanup_error:
            print(f"Warning: Output file rollback unlink failed ({type(cleanup_error).__name__}).")

    if reserved_count > 0:
        try:
            release_clip_quota(user_id, reserved_count)
        except Exception as cleanup_error:
            print(f"Warning: Quota release rollback failed ({type(cleanup_error).__name__}).")

    if total_incremented > 0:
        try:
            users_collection.update_one(
                {"_id": user_id},
                {"$inc": {"total_clips_generated": -total_incremented}}
            )
        except Exception as cleanup_error:
            print(f"Warning: Total clips rollback failed ({type(cleanup_error).__name__}).")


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
    total_incremented = 0

    created_record_ids = []
    created_files = []
    pipeline_outputs = []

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
            pipeline_outputs.append(source_path)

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

        total_incremented = len(clips)

        latest_user = users_collection.find_one({
            "_id": user["_id"]
        })

        reserved_count = 0
        total_incremented = 0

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
                    else (
                        FREE_PLAN_CLIPS_LIMIT
                        if latest_subscription.get("plan", "free") == "free"
                        else latest_subscription.get("clips_limit", FREE_PLAN_CLIPS_LIMIT)
                    )
                ),
                "clips_remaining": (
                    None if is_owner
                    else max(
                        0,
                        (
                            FREE_PLAN_CLIPS_LIMIT
                            if latest_subscription.get("plan", "free") == "free"
                            else latest_subscription.get("clips_limit", FREE_PLAN_CLIPS_LIMIT)
                        )
                        - latest_subscription.get("clips_used", 0)
                    )
                )
            }
        }

    except HTTPException:

        _rollback_generation_changes(
            user_id=user["_id"],
            created_record_ids=created_record_ids,
            created_files=created_files,
            reserved_count=reserved_count,
            total_incremented=total_incremented,
        )

        raise

    except Exception as error:

        _rollback_generation_changes(
            user_id=user["_id"],
            created_record_ids=created_record_ids,
            created_files=created_files,
            reserved_count=reserved_count,
            total_incremented=total_incremented,
        )

        print(f"Clipping error: {type(error).__name__}")

        err_msg = str(error).strip()
        err_lower = err_msg.lower()

        if (
            "temporarily blocked automated downloading" in err_lower
            or "temporarily rate-limited automated downloading" in err_lower
            or ("sign in to confirm" in err_lower and "not a bot" in err_lower)
        ):
            raise HTTPException(
                status_code=503,
                detail=(
                    "YouTube temporarily blocked automated downloading from the server. "
                    "Please upload an MP4 video directly using the Upload Video tab."
                )
            )

        if "private or unavailable" in err_lower:
            raise HTTPException(
                status_code=422,
                detail="This YouTube video is private or unavailable for download."
            )

        if "no compatible downloadable video format" in err_lower:
            raise HTTPException(
                status_code=422,
                detail="No compatible downloadable video format was found for this URL."
            )

        if "video download failed" in err_lower:
            raise HTTPException(
                status_code=422,
                detail="Video download failed. Please check the URL or upload an MP4 video directly."
            )

        raise HTTPException(
            status_code=500,
            detail="Video processing failed. Please try again or upload an MP4 video directly."
        )

    finally:
        for temp_output in pipeline_outputs:
            try:
                temp_output.unlink(missing_ok=True)
            except OSError as cleanup_error:
                print(
                    f"Warning: Temporary pipeline output cleanup failed "
                    f"({type(cleanup_error).__name__})."
                )


@app.post("/api/clips/generate")
def generate_clips(
    request: GenerateRequest,
    http_request: Request,
    user: dict = Depends(get_current_user)
):

    check_clips_database()

    verify_turnstile_token(
        request.turnstileToken,
        remote_ip=extract_client_ip(http_request)
    )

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
    http_request: Request,
    file: UploadFile = File(...),
    clipCount: int = Form(default=3, ge=1, le=10),
    aspectRatio: str = Form(default="9:16"),
    captions: bool = Form(default=True),
    turnstileToken: str | None = Form(default=None, max_length=4096),
    user: dict = Depends(get_current_user)
):

    check_clips_database()

    await run_in_threadpool(
        verify_turnstile_token,
        turnstileToken,
        extract_client_ip(http_request)
    )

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

        return await run_in_threadpool(
            _execute_clip_generation,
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
        try:
            upload_path.unlink(missing_ok=True)
        except OSError as cleanup_error:
            print(
                f"Warning: Temporary upload file cleanup failed "
                f"({type(cleanup_error).__name__})."
            )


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
