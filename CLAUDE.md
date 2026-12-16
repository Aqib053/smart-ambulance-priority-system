# Smart Ambulance Priority System

Prototype: camera + YOLO detects an ambulance → backend turns a traffic signal green → hospital dashboard gets an alert.

## Layout
- `backend/main.py` — FastAPI app. In-memory state (signal + one hospital alert), guarded by a lock. Expiry (green→red after 10s, acknowledged alert→idle after 60s) is computed lazily on GET, no background threads.
- `detection/detect_ambulance.py` — CLI detector (`--source` camera index or video file, `--headless`, `--consecutive`, `--cooldown`). POSTs to `/ambulance/detected`.
- `detection/dataset/` — tiny YOLO dataset (25 images, most unlabeled). Not enough to train a usable model. `data.yaml` has a hardcoded absolute path; fix before training.
- `frontend/*.html` — static pages polling the backend every 1s at `http://127.0.0.1:8000`. No build step; open in a browser.
- `detection/models/ambulance_best.pt` — **not in repo** (gitignored, original lost). Detector exits with a clear message without it.

## Run
```
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd backend && uvicorn main:app --port 8000
# separate terminal:
python detection/detect_ambulance.py --source video.mp4
```
Quick backend check without the detector: `POST /ambulance/detected` with `{"signal_id":"SIG_01"}`.

## Conventions
- Python 3.11 (numpy pinned to 1.26.4 for the torch version in use).
- Single-class model: class 0 = ambulance.
- Backend API: unknown signal → 404; acknowledge with no incoming alert → 409.

## Known gaps / TODO
- Need a real trained model (find a public ambulance dataset, fine-tune YOLO).
- Alert is a single global; ETA/type/severity are hardcoded demo values.
- No tests yet.
- Dashboard URLs are hardcoded to localhost.
