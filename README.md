# 🎬 Free Clipping – AI-Powered Video Clipping Tool

**Turn long videos into engaging short-form clips with intelligent video processing and automation.**

Free Clipping is a Python-based video clipping project designed to simplify the process of converting long-form videos into short, engaging clips suitable for platforms like YouTube Shorts, Instagram Reels, and TikTok.

The project uses automated video processing, transcription, clip selection, smart cropping, and caption rendering to make content creation easier and faster.

---

## ✨ Features

- **Video Ingestion:** Import videos for processing.
- **Audio Transcription:** Convert spoken content into text.
- **Viral Clip Selection:** Identify potentially engaging segments from longer videos.
- **Smart Cropping:** Automatically adjust video framing for short-form formats.
- **Caption Rendering:** Generate and render captions on video clips.
- **Automated Pipeline:** Connect multiple processing stages into a workflow.
- **Temporary Processing:** Manage intermediate files during video generation.

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| FFmpeg | Video and audio processing |
| OpenCV | Video processing and frame manipulation |
| MediaPipe | Media and visual processing |
| Transcription libraries | Speech-to-text processing |
| Git & GitHub | Version control and collaboration |

## 📁 Project Structure

```text
Free_Clipping/
│
├── .agent/
│   └── skills/
│       └── universal-clipper/
│
├── scripts/
│   ├── ingest.py
│   ├── pipeline.py
│   ├── render_captions.py
│   ├── smart_crop.py
│   ├── transcribe.py
│   └── viral_selector.py
│
├── temp_work/
│
├── .gitignore
├── requirements.txt
└── README.md
```

*Note: Temporary processing files and the Python virtual environment are excluded from version control.*

## ⚙️ Installation & Setup

### 1. Clone the repository

```bash
git clone https://github.com/ay340930-hue/Free_Clipping.git
```

### 2. Navigate to the project

```bash
cd Free_Clipping
```

### 3. Create a virtual environment

```bash
python -m venv .venv
```

### 4. Activate
