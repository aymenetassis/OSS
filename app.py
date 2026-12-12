import os
import threading
from flask import Flask, jsonify, request, send_from_directory
from dotenv import load_dotenv
from simulation import Simulation
from assistant import ask_assistant, detect_command

load_dotenv()
app = Flask(__name__, static_folder=None)
simulation = Simulation()


def response_state(message=None, ok=True):
    payload = {"ok": ok, "state": simulation.snapshot()}
    if message:
        payload["message"] = message
    return jsonify(payload)


@app.get("/")
def index():
    return send_from_directory(".", "index.html")


@app.get("/<path:filename>")
def static_files(filename):
    allowed = {"style.css", "script.js"}
    if filename in allowed:
        return send_from_directory(".", filename)
    return jsonify({"error": "Not found"}), 404


@app.get("/api/state")
def state():
    return response_state()


@app.post("/api/play")
def play():
    simulation.play()
    return response_state("Simulation running.")


@app.post("/api/pause")
def pause():
    simulation.pause()
    return response_state("Simulation paused.")


@app.post("/api/step")
def step():
    result = simulation.step()
    return response_state(result["message"], result["ok"])


@app.post("/api/reset")
def reset():
    simulation.reset()
    return response_state("Simulation reset.")


@app.post("/api/config")
def config():
    data = request.get_json(silent=True) or {}
    try:
        result = simulation.configure(data)
        return response_state(result["message"], result["ok"]), (200 if result["ok"] else 400)
    except (TypeError, ValueError) as exc:
        return response_state(str(exc), False), 400


@app.post("/api/assistant")
def assistant():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    if not message:
        return jsonify({"ok": False, "error": "Please enter a message."}), 400

    command = detect_command(message)
    if command:
        result = simulation.apply_command(command)
        if result["ok"]:
            return jsonify({"ok": True, "reply": result["message"], "state": simulation.snapshot()})
        return jsonify({"ok": False, "reply": result["message"], "state": simulation.snapshot()}), 400

    reply = ask_assistant(message, simulation.snapshot())
    return jsonify({"ok": True, "reply": reply, "state": simulation.snapshot()})


if __name__ == "__main__":
    simulation.start_worker()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
