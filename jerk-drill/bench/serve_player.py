"""Open the listening pack on loopback in browsers that restrict local audio files."""
import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


class ListeningFiles(BaseHTTPRequestHandler):
    def __init__(self, *args, directory, **kwargs):
        self.root = Path(directory).resolve()
        super().__init__(*args, **kwargs)

    def send_recording(self, body):
        name = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
        path = (self.root/name).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            self.send_error(404)
            return
        length = path.stat().st_size
        start, stop = 0, length-1
        requested = self.headers.get("Range")
        if requested:
            interval = re.fullmatch(r"bytes=(\d*)-(\d*)", requested)
            if interval and any(interval.groups()):
                first,last = interval.groups()
                if first:
                    start = int(first)
                    stop = min(stop,int(last)) if last else stop
                else:
                    start = max(0,length-int(last))
            else:
                start = length
            if start > stop or start >= length:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{length}")
                self.end_headers()
                return
        self.send_response(206 if requested else 200)
        self.send_header("Accept-Ranges","bytes")
        self.send_header("Content-Type",mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length",str(stop-start+1))
        if requested:
            self.send_header("Content-Range",f"bytes {start}-{stop}/{length}")
        self.end_headers()
        if body:
            with path.open("rb") as src:
                src.seek(start)
                left = stop-start+1
                try:
                    while left:
                        chunk = src.read(min(left,65536))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
                except (BrokenPipeError,ConnectionResetError):
                    pass

    def do_GET(self):
        self.send_recording(True)

    def do_HEAD(self):
        self.send_recording(False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path,nargs="?",default=Path.cwd())
    p.add_argument("--port",type=int,default=8765)
    args = p.parse_args()
    if not (args.directory/"index.html").is_file():
        p.error("Choose the directory containing index.html and its audio folder.")
    with ThreadingHTTPServer(("127.0.0.1",args.port),partial(ListeningFiles,directory=args.directory)) as server:
        print(f"Open http://127.0.0.1:{server.server_port} in your browser.",flush=True)
        server.serve_forever()
