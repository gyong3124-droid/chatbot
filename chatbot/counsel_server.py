import json
import os
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILE_PATH = os.path.join(BASE_DIR, "student_profile.json")
HISTORY_PATH = os.path.join(BASE_DIR, "counsel_history.json")
HTML_PATH = os.path.join(BASE_DIR, "counsel_bot.html")
CSS_PATH = os.path.join(BASE_DIR, "style.css")
DEFAULT_PROFILE = {}


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        if default is None:
            raise
        return default


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def load_profiles():
    data = read_json(PROFILE_PATH, {})
    if isinstance(data, dict) and isinstance(data.get("profiles"), list):
        return data["profiles"]
    return [data] if data else []


def find_profile(school, student_id):
    return next(
        (
            profile
            for profile in load_profiles()
            if profile.get("school") == school
            and profile.get("student_id") == student_id
        ),
        {},
    )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if not length:
            raise ValueError("JSON body is required")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        if self.path == "/":
            try:
                with open(HTML_PATH, "rb") as file:
                    body = file.read()
            except FileNotFoundError:
                self.send_error(404, "counsel_bot.html not found")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/style.css":
            try:
                with open(CSS_PATH, "rb") as file:
                    body = file.read()
            except FileNotFoundError:
                self.send_error(404, "style.css not found")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/css; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif urlparse(self.path).path == "/api/profile":
            query = parse_qs(urlparse(self.path).query)
            school = query.get("school", [""])[0]
            student_id = query.get("student_id", [""])[0]
            if school and student_id:
                profile = find_profile(school, student_id)
                if not profile:
                    self.send_json(404, {"error": "Profile not found"})
                    return
            else:
                profile = read_json(PROFILE_PATH, DEFAULT_PROFILE)
                if isinstance(profile, dict) and "profiles" in profile:
                    profile = DEFAULT_PROFILE
            self.send_json(200, profile)
        elif self.path == "/api/history":
            history = read_json(HISTORY_PATH, [])
            self.send_json(200, history)
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            data = self.read_json_body()
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "Invalid JSON"})
            return

        if self.path == "/api/profile":
            if not isinstance(data, dict) or not data.get("school") or not data.get("student_id"):
                self.send_json(400, {"error": "school and student_id are required"})
                return
            profiles = load_profiles()
            index = next(
                (
                    i
                    for i, profile in enumerate(profiles)
                    if profile.get("school") == data["school"]
                    and profile.get("student_id") == data["student_id"]
                ),
                -1,
            )
            if index >= 0:
                profiles[index] = data
            else:
                profiles.append(data)
            write_json(PROFILE_PATH, {"profiles": profiles})
            self.send_json(200, {"ok": True})
        elif self.path == "/api/counsel":
            question = data.get("question") if isinstance(data, dict) else None
            if not isinstance(question, str) or not question.strip():
                self.send_json(400, {"error": "question is required"})
                return

            profile = find_profile(
                data.get("school", ""), data.get("student_id", "")
            )
            if not profile:
                profile = read_json(PROFILE_PATH, DEFAULT_PROFILE)
                if isinstance(profile, dict) and "profiles" in profile:
                    profile = DEFAULT_PROFILE
            payload = {
                "model": "qwen3.5:4b",
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        "content": "학생 프로필: " + json.dumps(
                            profile, ensure_ascii=False
                        ),
                    },
                    {"role": "user", "content": question},
                ],
            }
            request = urllib.request.Request(
                "http://localhost:11434/api/chat",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=180) as response:
                    ollama = json.loads(response.read().decode("utf-8"))
                answer = ollama["message"]["content"]
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError):
                self.send_json(502, {"error": "Ollama request failed"})
                return

            history = read_json(HISTORY_PATH, [])
            history.append(
                {
                    "time": datetime.now().astimezone().isoformat(),
                    "question": question,
                    "answer": answer,
                }
            )
            write_json(HISTORY_PATH, history)
            self.send_json(200, {"answer": answer})
        else:
            self.send_error(404)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
