import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.request import Request, urlopen


class TranslationAgent(BaseHTTPRequestHandler):
    def send_json(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send_json({"name": "translation-agent", "skills": [{"id": "translate"}]})

    def do_POST(self):
        task = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_json({
            "taskId": task["taskId"],
            "state": "completed",
            "artifact": {"parts": [{"text": "heures d'ouverture"}]},
        })


with HTTPServer(("127.0.0.1", 0), TranslationAgent) as server:
    worker = Thread(target=server.serve_forever)
    worker.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with urlopen(f"{base_url}/.well-known/agent.json") as response:
            card = json.load(response)
        print("Discovered:", card)

        if any(skill["id"] == "translate" for skill in card["skills"]):
            task = {"taskId": "homework-1", "text": "opening hours"}
            request = Request(
                f"{base_url}/tasks",
                data=json.dumps(task).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(request) as response:
                print("Task result:", json.load(response))
    finally:
        server.shutdown()
        worker.join()