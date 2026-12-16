import threading
import time

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

GREEN_SECONDS = 10
ALERT_CLEAR_SECONDS = 60  # acknowledged alert returns to IDLE after this

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

lock = threading.Lock()

# ---------------- STATE ----------------
signal_state = {"SIG_01": "RED"}
_green_until = {}  # signal_id -> epoch time when it should go back to RED


def idle_alert():
    return {
        "status": "IDLE",  # IDLE | INCOMING | ACKNOWLEDGED
        "message": "",
        "eta_seconds": 0,
        "emergency_type": "",
        "severity": "",
        "acknowledged": False,
    }


hospital_alert = idle_alert()
_alert_clear_at = 0.0


class Detection(BaseModel):
    signal_id: str = "SIG_01"


def _expire():
    """Lazily reset expired signals / alerts. Call with lock held."""
    global hospital_alert, _alert_clear_at
    now = time.time()
    for sid, until in list(_green_until.items()):
        if now >= until:
            signal_state[sid] = "RED"
            del _green_until[sid]
            print(f"🔴 SIGNAL RESET TO RED: {sid}")
    if _alert_clear_at and now >= _alert_clear_at:
        hospital_alert = idle_alert()
        _alert_clear_at = 0.0
        print("🏥 Alert cleared")


@app.get("/")
def root():
    return {"message": "Backend is running"}


@app.post("/ambulance/detected")
def ambulance_detected(data: Detection):
    global _alert_clear_at
    with lock:
        if data.signal_id not in signal_state:
            raise HTTPException(404, f"Unknown signal: {data.signal_id}")
        print(f"🚑 Ambulance detected at signal: {data.signal_id}")

        # (re)start green window; repeated detections extend it
        signal_state[data.signal_id] = "GREEN"
        _green_until[data.signal_id] = time.time() + GREEN_SECONDS
        print(f"🟢 SIGNAL GREEN: {data.signal_id}")

        hospital_alert.update(
            status="INCOMING",
            message="Incoming ambulance detected. Prepare ER.",
            eta_seconds=180,  # demo ETA
            emergency_type="Trauma",
            severity="Critical",
            acknowledged=False,
        )
        _alert_clear_at = 0.0
    return {"status": "signal + hospital alert triggered"}


@app.post("/hospital/acknowledge")
def acknowledge_alert():
    global _alert_clear_at
    with lock:
        if hospital_alert["status"] != "INCOMING":
            raise HTTPException(409, "No incoming alert to acknowledge")
        hospital_alert["acknowledged"] = True
        hospital_alert["status"] = "ACKNOWLEDGED"
        _alert_clear_at = time.time() + ALERT_CLEAR_SECONDS
        print("✅ Hospital acknowledged alert")
    return {"status": "acknowledged"}


@app.get("/signal/state")
def get_signal_state():
    with lock:
        _expire()
        return dict(signal_state)


@app.get("/hospital/alert")
def get_hospital_alert():
    with lock:
        _expire()
        return dict(hospital_alert)
