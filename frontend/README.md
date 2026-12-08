# Free Clipping — Frontend

A React + Vite interface for the Free Clipping video-to-short-clips project.

## Requirements

- Node.js 18+
- npm
- A running backend that exposes `POST /api/clips/generate`

## Run locally

```bash
npm install
```

Copy `.env.example` to `.env` and set your backend URL:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Then start the frontend:

```bash
npm run dev
```

Open http://localhost:5173.

## Backend API contract expected by this UI

### Request

`POST /api/clips/generate`

```json
{
  "url": "https://www.youtube.com/watch?v=...",
  "clipCount": 5,
  "aspectRatio": "9:16",
  "captions": true
}
```

### Response

```json
{
  "source": {
    "title": "Example source video",
    "thumbnailUrl": "https://example.com/source.jpg"
  },
  "clips": [
    {
      "id": "clip-1",
      "title": "Interesting moment",
      "startTime": 42,
      "endTime": 78,
      "duration": "0:36",
      "thumbnailUrl": "https://example.com/clip.jpg",
      "videoUrl": "https://example.com/preview.mp4",
      "downloadUrl": "https://example.com/download/clip-1"
    }
  ]
}
```

The frontend is not a video downloader or clipping backend by itself. It sends the URL and options to your backend, which must validate the source, process the media, and return the generated clip URLs. Make sure the backend only processes videos you own or are authorized to use and complies with the source platform's terms.

## Build

```bash
npm run build
```
