import os
import threading
import time
import requests
from fastapi import FastAPI

app = FastAPI()

HORDE_API_KEY = os.environ.get("HORDE_API_KEY", "")
TARGET_API_URL = os.environ.get("TARGET_API_URL", "")
TARGET_API_KEY = os.environ.get("TARGET_API_KEY", "none")
MODEL_NAME = os.environ.get("MODEL_NAME", "")
WORKER_NAME = os.environ.get("WORKER_NAME", "RunxBuild-Horde-Worker")

HORDE_BASE = "https://aihorde.net"
horde_headers = {
    "apikey": HORDE_API_KEY,
    "Client-Agent": "CustomPythonBridge:1.0:user",
    "Content-Type": "application/json",
}

def poll_horde():
    while True:
        try:
            pop_payload = {
                "name": WORKER_NAME,
                "models": [MODEL_NAME],
                "max_length": 1024,
                "max_context_length": 4096,
                "nsfw": False,
                "bridge_agent": "CustomPythonBridge:1.0:user",
            }
            pop_res = requests.post(
                f"{HORDE_BASE}/generate/text/pop",
                json=pop_payload,
                headers=horde_headers,
                timeout=15,
            )
            data = pop_res.json()
            job_id = data.get("id")
            if not job_id:
                time.sleep(3)
                continue

            prompt = data["payload"]["prompt"]
            max_tokens = data["payload"].get("max_length", 256)
            temperature = data["payload"].get("temperature", 0.7)

            llm_headers = {"Content-Type": "application/json"}
            if TARGET_API_KEY and TARGET_API_KEY.lower() != "none":
                llm_headers["Authorization"] = f"Bearer {TARGET_API_KEY}"

            llm_payload = {
                "model": MODEL_NAME,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            llm_res = requests.post(
                TARGET_API_URL, json=llm_payload, headers=llm_headers, timeout=60
            )
            llm_res.raise_for_status()
            reply_text = llm_res.json()["choices"]["message"]["content"]

            requests.post(
                f"{HORDE_BASE}/generate/text/submit",
                json={"id": job_id, "generation": reply_text, "state": "ok"},
                headers=horde_headers,
                timeout=15,
            )
        except Exception as e:
            print(f"Bridge error: {e}")
            time.sleep(5)

threading.Thread(target=poll_horde, daemon=True).start()

@app.get("/")
def health():
    return {"status": "worker running"}
