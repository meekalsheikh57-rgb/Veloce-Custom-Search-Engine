import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

from src.search_engine import SearchEngine


class SearchHandler(BaseHTTPRequestHandler):
    engine = None
    page_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "templates", "index.html"
    )

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _find_document(self, filename):
        for document in self.engine.documents:
            if document["name"] == filename:
                return document
        return None

    def do_GET(self):
        request = urlsplit(self.path)
        parameters = parse_qs(request.query, keep_blank_values=True)

        if request.path == "/":
            with open(self.page_path, "rb") as page:
                body = page.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if request.path == "/api/info":
            self._send_json({
                "documents": len(self.engine.documents),
                "terms": self.engine.trie.word_count,
            })
            return

        if request.path == "/api/document":
            filename = parameters.get("name", [""])[0]
            document = self._find_document(filename)
            if document is None:
                self._send_json({"error": "Document not found."}, 404)
                return
            file_type = "pdf" if filename.lower().endswith(".pdf") else "txt"
            self._send_json({
                "name": filename,
                "file_type": file_type,
                "text": document["text"] if file_type == "txt" else "",
                "file_url": (
                    "/api/file?name=" + quote(filename, safe="")
                    if file_type == "pdf" else ""
                ),
            })
            return

        if request.path == "/api/file":
            filename = parameters.get("name", [""])[0]
            document = self._find_document(filename)
            if document is None or not filename.lower().endswith(".pdf"):
                self.send_error(404)
                return
            path = os.path.join(self.engine.data_directory, document["name"])
            with open(path, "rb") as source:
                body = source.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition", "inline")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        query = parameters.get("q", [""])[0]
        if request.path == "/api/suggestions":
            self._send_json(self.engine.live_suggestions(query))
            return
        if request.path == "/api/search":
            self._send_json(self.engine.search(query, top_k=10))
            return
        self.send_error(404)


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    engine = SearchEngine(os.path.join(root, "data"))
    SearchHandler.engine = engine
    host = os.environ.get("SEARCH_HOST", "127.0.0.1")
    port = int(os.environ.get("SEARCH_PORT", "8000"))
    with ThreadingHTTPServer((host, port), SearchHandler) as server:
        print(
            "Indexed {} documents and {} terms.".format(
                len(engine.documents), engine.trie.word_count
            )
        )
        print("Veloce Search Engine is running at http://{}:{}/".format(host, port))
        print("Press Ctrl+C to stop.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nSearch engine stopped.")


if __name__ == "__main__":
    main()
