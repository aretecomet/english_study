"""내 PC에서만 도는 서버. 화면 파일을 내주고, '추가' 화면이 보낸 링크를 처리한다."""

import json
import sys
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from add_video import SITE, add_and_upload

PORT = 8123
ADDRESS = f"http://localhost:{PORT}"
one_at_a_time = threading.Lock()  # 링크 두 개를 동시에 처리하다 목록 파일이 꼬이지 않게 한다


class Handler(SimpleHTTPRequestHandler):
    # GET(파일 주세요)은 SimpleHTTPRequestHandler가 알아서 처리한다.

    def do_POST(self):
        """POST(이것 좀 처리해 주세요). 화면이 보낸 링크를 받아 대본을 만든다."""
        # 내가 연 다른 웹사이트가 몰래 이 서버에 일을 시키지 못하게, 우리 화면이 보낸 것만 받는다.
        if self.path != "/add" or self.headers.get("Origin") != ADDRESS:
            self.send_error(403)
            return
        try:
            length = min(int(self.headers.get("Content-Length", 0)), 10_000)
            link = str(json.loads(self.rfile.read(length))["link"])
            with one_at_a_time:
                self.reply(200, add_and_upload(link))
        except (ValueError, KeyError, TypeError) as error:
            self.reply(400, {"error": str(error)})

    def reply(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")  # 고친 화면이 바로 보이게 한다
        super().end_headers()

    def log_request(self, *args):
        pass  # 파일을 줄 때마다 검은 창에 글자가 쌓이지 않게 한다


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # 같은 서버가 두 개 켜지지 않게 한다


if __name__ == "__main__":
    open_browser = "--open" in sys.argv
    try:
        # 127.0.0.1은 '이 컴퓨터 자신'이라는 뜻이다. 다른 기기에서는 접속할 수 없다.
        server = Server(("127.0.0.1", PORT), partial(Handler, directory=SITE))
    except OSError:
        print("이미 켜져 있습니다. 브라우저에서 확인하세요:", ADDRESS)
        if open_browser:
            webbrowser.open(ADDRESS + "/#add")
        sys.exit()

    print("켜졌습니다:", ADDRESS)
    print("이 창을 닫으면 꺼집니다.")
    if open_browser:
        webbrowser.open(ADDRESS + "/#add")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
