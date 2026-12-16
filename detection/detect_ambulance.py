"""Ambulance detector: reads a camera or video file, runs YOLO, and notifies the backend.

Examples:
    python detect_ambulance.py                      # webcam 0
    python detect_ambulance.py --source demo.mp4    # video file
    python detect_ambulance.py --source demo.mp4 --headless
"""
import argparse
import os
import sys
import time

import cv2
import requests
from requests.exceptions import RequestException

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL = os.path.join(BASE_DIR, "models", "ambulance_best.pt")


def parse_args():
    p = argparse.ArgumentParser(description="Smart Ambulance detector")
    p.add_argument("--source", default="0", help="camera index or video file path (default: 0)")
    p.add_argument("--model", default=DEFAULT_MODEL, help="path to YOLO .pt weights")
    p.add_argument("--backend", default="http://127.0.0.1:8000/ambulance/detected")
    p.add_argument("--signal-id", default="SIG_01")
    p.add_argument("--conf", type=float, default=0.55, help="confidence threshold")
    p.add_argument("--consecutive", type=int, default=3,
                   help="frames in a row with a detection required before alerting")
    p.add_argument("--cooldown", type=float, default=15, help="seconds between backend alerts")
    p.add_argument("--headless", action="store_true", help="no preview window")
    return p.parse_args()


def open_source(source):
    cap = cv2.VideoCapture(int(source) if source.isdigit() else source)
    if not cap.isOpened():
        sys.exit(f"❌ Cannot open source: {source}")
    return cap


def notify_backend(args):
    try:
        r = requests.post(args.backend, json={"signal_id": args.signal_id}, timeout=3)
    except RequestException as e:
        print("❌ Failed to contact backend:", e)
        return False
    if r.status_code != 200:
        print("⚠️ Backend rejected request:", r.status_code, r.text)
        return False
    print("🚑 Ambulance confirmed → signal triggered")
    return True


def main():
    args = parse_args()

    if not os.path.exists(args.model):
        sys.exit(
            f"❌ YOLO model not found: {args.model}\n"
            "➡ Train one (see README) or pass --model path/to/weights.pt"
        )

    from ultralytics import YOLO  # slow import; do it after cheap checks

    print("✅ Loading model...")
    model = YOLO(args.model)
    cap = open_source(args.source)
    is_file = not args.source.isdigit()
    print("📷 Source opened")

    streak = 0
    last_trigger = 0.0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("ℹ️ End of video" if is_file else "⚠️ Failed to read frame")
                break

            try:
                results = model(frame, conf=args.conf, verbose=False)
            except Exception as e:
                print("❌ Inference failed:", e)
                break

            found = False
            for result in results:
                if result.boxes is None:
                    continue
                for box in result.boxes:
                    if int(box.cls[0]) != 0:  # single-class model: 0 = ambulance
                        continue
                    found = True
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.putText(frame, f"AMBULANCE {float(box.conf[0]):.2f}", (x1, max(y1 - 10, 15)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            streak = streak + 1 if found else 0

            now = time.time()
            if streak >= args.consecutive and now - last_trigger > args.cooldown:
                if notify_backend(args):
                    last_trigger = now

            if not args.headless:
                cv2.imshow("Smart Ambulance Detection", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    print("👋 Exiting")
                    break
    except KeyboardInterrupt:
        print("👋 Interrupted")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
