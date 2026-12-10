# 🎬 Free Clipping

### Turn long videos into engaging short-form content — automatically.

[![Live Website](https://img.shields.io/badge/Live-Website-brightgreen?style=for-the-badge)](https://freeclipping.netlify.app)
[![Backend](https://img.shields.io/badge/Backend-Render-purple?style=for-the-badge)](https://free-clipping.onrender.com)
[![Python](https://img.shields.io/badge/Python-3-blue?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

**Free Clipping** is a full-stack web application that transforms long-form YouTube videos into short, vertical clips suitable for platforms like YouTube Shorts, Instagram Reels, and TikTok.

The application automates video processing, clip generation, smart framing, and caption rendering — helping content creators produce short-form videos with less manual effort.

🌐 **Live Application:** https://freeclipping.netlify.app

---

## ✨ Features

### 🎥 Automated Video Clipping
- Generate multiple short clips from a YouTube video URL.
- Automated video processing pipeline.
- Configurable clip generation count.
- Generated clips designed for short-form content.

### 📱 Smart Video Formatting
- Automatic video framing and cropping.
- Vertical 9:16 aspect ratio.
- Optimized output for short-form platforms.

### 💬 Automatic Captions
- Speech transcription.
- Caption generation and rendering.
- Option to enable or disable captions.

### 🔐 User Authentication
- User registration and login.
- Secure password hashing.
- Session-based authentication using HTTP-only cookies.
- Protected user-specific features.

### 📊 Usage & Subscription Management
- Free plan with limited monthly clip usage.
- Creator and Pro Creator plans.
- Clip usage tracking.
- Remaining clip quota calculation.
- Special owner account with unlimited access.

### 💳 Payment Integration
- Razorpay payment gateway integration.
- Live payment checkout.
- Server-side payment signature verification.
- Payment records stored in MongoDB.
- Subscription plan activation after successful payment verification.

### 📁 My Clips
- Save generated clip records.
- View previously generated clips.
- Watch and download generated videos.
- Manage saved clip history.

---

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| React | Frontend user interface |
| Vite | Frontend development and build tool |
| JavaScript | Frontend functionality |
| Python | Backend and video processing |
| FastAPI | REST API development |
| MongoDB Atlas | Database |
| Razorpay | Payment gateway |
| FFmpeg | Video and audio processing |
| OpenCV | Video processing |
| MediaPipe | Visual processing |
| Git & GitHub | Version control |
| Netlify | Frontend deployment |
| Render | Backend deployment |

---

## 🏗️ Application Architecture

```text
                  USER
                    |
                    v
          React + Vite Frontend
             (Netlify)
                    |
                    | HTTP Requests
                    v
             FastAPI Backend
                (Render)
                    |
          +---------+---------+
          |         |         |
          v         v         v
       MongoDB   Video      Razorpay
       Atlas    Pipeline    Payments
                   |
                   v
             Generated Clips
                   |
                   v
             My Clips / Download
```

---

## 📂 Project Structure

```text
Free_Clipping/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── ...
│   ├── public/
│   ├── package.json
│   └── ...
│
├── scripts/
│   ├── ingest.py
│   ├── pipeline.py
│   ├── render_captions.py
│   ├── smart_crop.py
│   ├── transcribe.py
│   └── viral_selector.py
│
├── final_clips/
│
├── main.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 🚀 Getting Started

Follow these instructions to run the project locally.

### 1. Clone the repository

```bash
git clone https://github.com/ay340930-hue/Free_Clipping.git
```

### 2. Navigate to the project

```bash
cd Free_Clipping
```

### 3. Backend Setup

Create a Python virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root directory.

Add the following variables:

```env
MONGO_URI=your_mongodb_connection_string
MONGO_DB_NAME=FreeClipping

SECRET_KEY=your_secure_session_secret

COOKIE_SECURE=false
COOKIE_SAMESITE=lax

RAZORPAY_KEY_ID=your_razorpay_key_id
RAZORPAY_KEY_SECRET=your_razorpay_key_secret
```

**Important:**
- Replace the example values with your own credentials.
- Never commit your `.env` file to GitHub.
- Keep Razorpay Key Secret and MongoDB credentials on the backend only.
- Use appropriate secure cookie settings for your production deployment.

### 5. Start the Backend

```bash
python -m uvicorn main:app --reload --port 8000
```

Backend URL:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### 6. Frontend Setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create a frontend `.env` file:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Open:

```text
http://localhost:5173
```

---

## 💰 Available Plans

| Plan | Price | Clip Limit |
|---|---:|---:|
| Free | ₹0 | 10 clips |
| Creator | ₹299 | 100 clips |
| Pro Creator | ₹699 | 300 clips |

Payments are processed through Razorpay. The backend verifies successful payments before activating the purchased plan.

*Plan pricing and limits may change.*

---

## 🔌 Important API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Register a new user |
| POST | `/api/auth/login` | User login |
| GET | `/api/auth/me` | Get current user |
| POST | `/api/auth/logout` | User logout |
| POST | `/api/clips/generate` | Generate video clips |
| GET | `/api/usage` | Get usage information |
| GET | `/api/clips/history` | Get saved clip history |
| POST | `/api/payment/create-order` | Create Razorpay order |
| POST | `/api/payment/verify` | Verify payment |

For the complete API documentation, run the backend and visit `/docs`.

---

## 🌍 Deployment

Free Clipping is deployed using:

| Component | Platform |
|---|---|
| Frontend | Netlify |
| Backend | Render |
| Database | MongoDB Atlas |
| Payment Gateway | Razorpay |

**Live Links**

- Website: https://freeclipping.netlify.app
- Backend: https://free-clipping.onrender.com
- API Documentation: https://free-clipping.onrender.com/docs

---

## 🔒 Security

Security measures implemented in the application include:

- Password hashing using bcrypt.
- HTTP-only session cookies.
- Server-side authentication checks.
- Protected user-specific clip history.
- Server-side Razorpay payment signature verification.
- Environment-based configuration for sensitive credentials.
- CORS configuration for approved frontend origins.

Never expose private API keys, database credentials, or session secrets in frontend code or public repositories.

---

## 🚧 Current Limitations

- Vertical 9:16 output is currently supported.
- Square (1:1) and landscape (16:9) formats are not yet available.
- Video generation depends on backend processing resources.
- The free Render instance may take additional time to respond after inactivity.

---

## 🔮 Future Improvements

- Support for additional video sources.
- More aspect ratios and customizable video layouts.
- Improved clip selection and editing controls.
- More caption customization options.
- Recurring subscription billing.
- Faster video processing and scalability.
- Additional creator-focused features.

---

## 👨‍💻 Author

**Anshika Yadav**

Computer Science & Engineering Student | Full-Stack Developer

- GitHub: https://github.com/ay340930-hue
- Project: https://github.com/ay340930-hue/Free_Clipping

---

## ⭐ Support

If you find this project interesting, consider giving the repository a star ⭐.

Feedback, suggestions, and contributions are welcome!

**Built with ❤️ using React, FastAPI, Python, and MongoDB.**
