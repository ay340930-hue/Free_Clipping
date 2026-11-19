import os
import sys
import argparse
import subprocess
import shutil
import cv2
import numpy as np

def get_ffmpeg_path():
    """Locates ffmpeg in system PATH or .venv/Scripts."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    venv_ff = os.path.join(sys.prefix, "Scripts", "ffmpeg.exe")
    if os.path.exists(venv_ff):
        return venv_ff
    return "ffmpeg"

def get_face_detector():
    """Initializes MediaPipe Face Detection with OpenCV Cascade fallback."""
    try:
        import mediapipe as mp
        mp_face = mp.solutions.face_detection
        detector = mp_face.FaceDetection(model_selection=1, min_detection_confidence=0.5)
        print("[SmartCrop] Using MediaPipe Face Detection engine.")
        return ("mediapipe", detector)
    except Exception as e:
        print(f"[SmartCrop] MediaPipe not available ({e}). Using OpenCV Haar Cascade fallback.")
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        face_cascade = cv2.CascadeClassifier(cascade_path)
        return ("opencv", face_cascade)

def detect_primary_face(frame_rgb, detector_tuple):
    """Returns (center_x_norm, center_y_norm, box_area_norm) or None."""
    det_type, detector = detector_tuple
    h, w, _ = frame_rgb.shape

    if det_type == "mediapipe":
        results = detector.process(frame_rgb)
        if not results.detections:
            return None
        # Pick detection with largest bounding box area
        best_det = None
        max_area = 0
        for det in results.detections:
            bb = det.location_data.relative_bounding_box
            area = bb.width * bb.height
            if area > max_area:
                max_area = area
                best_det = bb
        if best_det:
            cx = best_det.xmin + (best_det.width / 2.0)
            cy = best_det.ymin + (best_det.height / 2.0)
            return (cx, cy, max_area)
    else:
        gray = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2GRAY)
        faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
        if len(faces) == 0:
            return None
        # Pick largest face
        best_face = max(faces, key=lambda f: f[2] * f[3])
        x, y, fw, fh = best_face
        cx = (x + fw / 2.0) / w
        cy = (y + fh / 2.0) / h
        area = (fw * fh) / (w * h)
        return (cx, cy, area)
    return None

def make_blurred_pillarbox(frame, target_w=1080, target_h=1920):
    """Creates a 9:16 canvas with blurred background and centered sharp foreground."""
    orig_h, orig_w, _ = frame.shape
    
    # Background: cover target canvas and blur
    bg_scale = max(target_w / orig_w, target_h / orig_h)
    bg_w = int(orig_w * bg_scale)
    bg_h = int(orig_h * bg_scale)
    bg_resized = cv2.resize(frame, (bg_w, bg_h), interpolation=cv2.INTER_LINEAR)
    
    # Center crop background to target_w, target_h
    start_x = (bg_w - target_w) // 2
    start_y = (bg_h - target_h) // 2
    bg_cropped = bg_resized[start_y:start_y+target_h, start_x:start_x+target_w]
    bg_blurred = cv2.GaussianBlur(bg_cropped, (51, 51), 0)
    bg_dimmed = (bg_blurred * 0.6).astype(np.uint8)

    # Foreground: fit width (target_w)
    fg_scale = target_w / orig_w
    fg_w = target_w
    fg_h = int(orig_h * fg_scale)
    fg_resized = cv2.resize(frame, (fg_w, fg_h), interpolation=cv2.INTER_LANCZOS4)

    # Place foreground in center of background
    offset_y = (target_h - fg_h) // 2
    canvas = bg_dimmed.copy()
    canvas[offset_y:offset_y+fg_h, 0:fg_w] = fg_resized
    return canvas

def make_crop_frame(frame, center_x_norm, target_w=1080, target_h=1920):
    """Crops a 9:16 vertical window around center_x_norm from the original frame."""
    orig_h, orig_w, _ = frame.shape
    
    # Desired crop width to achieve 9:16
    desired_crop_w = int(orig_h * (target_w / target_h))
    if desired_crop_w >= orig_w:
        # Source video is narrower than 9:16
        return make_blurred_pillarbox(frame, target_w, target_h)

    center_pixel_x = int(center_x_norm * orig_w)
    x1 = max(0, center_pixel_x - (desired_crop_w // 2))
    x2 = x1 + desired_crop_w
    if x2 > orig_w:
        x2 = orig_w
        x1 = x2 - desired_crop_w

    cropped = frame[:, x1:x2]
    return cv2.resize(cropped, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)

def process_smart_crop(input_video: str, output_video: str, start_sec: float = 0.0, end_sec: float = None, 
                       fps_target: int = 60, mode: str = "auto"):
    """
    Renders a smoothed 9:16 vertical video crop from input_video between [start_sec, end_sec].
    Applies EMA filter on face tracking and falls back smoothly to blurred pillarbox if no face for > 1.5s.
    """
    cap = cv2.VideoCapture(input_video)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {input_video}")

    orig_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    video_dur = total_frames / orig_fps

    if end_sec is None or end_sec > video_dur:
        end_sec = video_dur

    start_frame = int(start_sec * orig_fps)
    end_frame = int(end_sec * orig_fps)
    clip_frames = max(1, end_frame - start_frame)

    print(f"[SmartCrop] Processing range {start_sec:.2f}s -> {end_sec:.2f}s ({clip_frames} frames @ {orig_fps:.1f}fps)")
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    target_w, target_h = 1080, 1920
    detector_tuple = get_face_detector()

    # EMA smoothing state
    ema_center_x = 0.5
    alpha = 0.08  # Temporal smoothing factor (smaller = smoother)
    no_face_frames = 0
    no_face_threshold_frames = int(1.5 * orig_fps)

    temp_raw_video = output_video + ".raw.mp4"
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out_writer = cv2.VideoWriter(temp_raw_video, fourcc, orig_fps, (target_w, target_h))

    current_frame_idx = start_frame
    while current_frame_idx < end_frame:
        ret, frame = cap.read()
        if not ret:
            break

        # Detect face every 2 frames for speed, or every frame
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_info = detect_primary_face(frame_rgb, detector_tuple)

        if face_info is not None:
            no_face_frames = 0
            det_cx, _, _ = face_info
            ema_center_x = (alpha * det_cx) + ((1.0 - alpha) * ema_center_x)
            rendered_frame = make_crop_frame(frame, ema_center_x, target_w, target_h)
        else:
            no_face_frames += 1
            if no_face_frames > no_face_threshold_frames or mode == "pillarbox":
                rendered_frame = make_blurred_pillarbox(frame, target_w, target_h)
            else:
                rendered_frame = make_crop_frame(frame, ema_center_x, target_w, target_h)

        out_writer.write(rendered_frame)
        current_frame_idx += 1

    cap.release()
    out_writer.release()

    # Remux audio from original source using ffmpeg
    ff_bin = get_ffmpeg_path()
    print(f"[SmartCrop] Merging original audio using {ff_bin} ({start_sec}s - {end_sec}s)...")
    ffmpeg_cmd = [
        ff_bin, "-y",
        "-ss", str(start_sec),
        "-t", str(end_sec - start_sec),
        "-i", input_video,
        "-i", temp_raw_video,
        "-map", "1:v:0",
        "-map", "0:a:0?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-r", str(fps_target),
        "-pix_fmt", "yuv420p",
        output_video
    ]

    try:
        subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if os.path.exists(temp_raw_video):
            os.remove(temp_raw_video)
        print(f"[SmartCrop] Successfully generated cropped video: {output_video}")
    except Exception as e:
        print(f"[SmartCrop] Warning: ffmpeg audio remux failed ({e}). Renaming raw video.")
        if os.path.exists(temp_raw_video):
            if os.path.exists(output_video):
                os.remove(output_video)
            os.rename(temp_raw_video, output_video)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Smart 9:16 Video Cropping with MediaPipe face tracking & blurred pillarbox")
    parser.add_argument("--input", required=True, help="Input video path")
    parser.add_argument("--output", required=True, help="Output cropped video path")
    parser.add_argument("--start", type=float, default=0.0, help="Start timestamp in seconds")
    parser.add_argument("--end", type=float, default=None, help="End timestamp in seconds")
    parser.add_argument("--fps", type=int, default=60, help="Target FPS (30 or 60)")
    parser.add_argument("--mode", default="auto", help="auto, crop, or pillarbox")

    args = parser.parse_args()
    process_smart_crop(args.input, args.output, args.start, args.end, args.fps, args.mode)

