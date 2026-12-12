import os
import re
import requests


SUPPORTED = {
    "start": "play",
    "play": "play",
    "pause": "pause",
    "stop": "pause",
    "reset": "reset",
    "step": "step",
}


def detect_command(text):
    value = text.lower().strip()
    for word, action in SUPPORTED.items():
        if re.search(rf"\b{word}\b", value):
            return {"action": action}
    match = re.search(r"(?:increase|set|change|make).*?(?:buffer|capacity).*?(\d+)", value)
    if match:
        return {"action": "config", "values": {"capacity": int(match.group(1))}}
    return None


def ask_assistant(message, state):
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    enabled = os.getenv("AI_ENABLED", "true").lower() == "true"
    if not enabled or not api_key or api_key == "YOUR_API_KEY":
        return local_answer(message, state)

    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    system = (
        "You are the ProcessFlow AI Assistant for an Operating Systems II university project. "
        "Explain processes, threads, semaphores, mutexes, critical sections, and producer-consumer synchronization. "
        "Answer in the user's language (English, French, or Arabic). Do not claim to have changed simulation state. "
        f"Current simulation JSON: {state}"
    )
    try:
        result = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": model, "temperature": 0.3, "messages": [{"role": "system", "content": system}, {"role": "user", "content": message}]},
            timeout=20,
        )
        result.raise_for_status()
        return result.json()["choices"][0]["message"]["content"]
    except Exception:
        return "The AI service is temporarily unavailable. I can still answer basic ProcessFlow questions locally, and the simulation remains fully functional."


def local_answer(message, state):
    text = message.lower()
    sem = state["semaphores"]
    if "semaphore" in text or "empty" in text or "full" in text:
        return f"Current semaphores: empty = {sem['empty']} available slots, full = {sem['full']} occupied slots, mutex = {'available' if sem['mutex'] else 'locked'}."
    if "waiting" in text or "blocked" in text:
        return "A producer waits when empty is 0, meaning the bounded buffer is full. A consumer waits when full is 0, meaning there is no item to consume."
    if "mutex" in text or "critical" in text:
        return "The mutex protects the critical section where the shared buffer is read or modified, preventing two processes from changing it at the same time."
    if "producer" in text or "consumer" in text:
        return "Producers add items after acquiring empty and mutex. Consumers acquire full and mutex before removing an item. This prevents overflow, underflow, and race conditions."
    return "I can explain the producer-consumer problem, semaphores, mutexes, critical sections, and the current simulation. Try asking why a process is waiting or what the semaphore values mean."
