"""CheckMate: a loopback-only, stateless HTTP server for a single student's browser."""

import argparse
import base64
import errno
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit
import webbrowser

from documents import parse_document
from checks import run_check
from requirements import EXAMPLE, extract_rules, CATALOG
import model

BASE = Path(__file__).resolve().parent
TYPES = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".svg": "image/svg+xml",
}
COURSE = ("期末大作业.docx", "期末大作业实验报告.docx")


def course_sources(folder):
    sources = []
    if folder:
        for name in COURSE:
            file = folder / name
            if file.is_file() and file.stat().st_size <= 8 * 1024**2:
                try:
                    sources.append(
                        dict(
                            name=name,
                            text=parse_document(name, file.read_bytes()),
                            size=file.stat().st_size,
                        )
                    )
                except (OSError, ValueError):
                    pass
    return sources or [dict(name="课程要求示例.txt", text=EXAMPLE, size=len(EXAMPLE.encode()))]


def string(s, limit=80000):
    if not isinstance(s, str) or not s.strip() or len(s) > limit:
        raise ValueError(f"请提供 1 至 {limit} 个字符的有效内容。")
    return s.strip()


def audit(data, rules):
    t = perf_counter()
    report = string(data.get("report"))
    choices = data.get("choices")
    if not isinstance(choices, dict) or not choices:
        raise ValueError("请至少选择一个检查项目。")
    usage = {"input": 0, "output": 0}
    results = []
    for rule in rules:
        key = rule["id"]
        if key not in choices:
            continue
        value = choices[key]
        if rule["unit"]:
            if type(value) is not int or not 1 <= value <= 99999:
                raise ValueError("请确认检查数量为正整数。")
            rule.update(edited=value != rule["threshold"] or rule["conflict"], threshold=value)
        if key == "semantic":
            result = model.semantic_check(report, rule["question"], usage)
        else:
            result = run_check(key, report, rule["threshold"])
        results.append({**rule, **result})
    if not results:
        raise ValueError("所选检查项与要求文件不匹配，请重新提取。")
    return dict(items=results, usage=usage, seconds=round(perf_counter() - t, 2), model=model.MODEL)


def api(path, data):
    if path == "/api/file":
        name = string(data.get("name"), 250)
        try:
            raw = base64.b64decode(data["content"], validate=True)
        except (ValueError, TypeError, KeyError):
            raise ValueError("文件数据异常。")
        return dict(text=parse_document(name, raw), name=name, size=len(raw))
    sources = data.get("sources")
    if not isinstance(sources, list) or len(sources) > 5:
        raise ValueError("最多同时选择 5 份要求文件。")
    sources = [{"name": string(s["name"], 250), "text": string(s["text"])} for s in sources]
    if path == "/api/rules":
        return extract_rules(sources)
    if path == "/api/ask":
        return model.answer(
            sources, string(data.get("question"), 450), str(data.get("previous", ""))
        )
    if path == "/api/audit":
        return audit(data, extract_rules(sources))
    raise ValueError("不支持的操作。")


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind="application/json", code=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        host = self.headers.get("Host")
        return (
            host in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
            and self.headers.get("Origin", "http://" + host) == "http://" + host
        )

    def do_GET(self):
        if not self.allowed():
            return self.reply({}, code=403)
        path = urlsplit(self.path).path
        if path == "/api/init":
            sources = self.server.sources
            return self.reply(
                dict(
                    sources=sources,
                    rules=extract_rules(sources),
                    model=model.MODEL,
                    online=model.available(),
                    example=(BASE / "example.txt").read_text(encoding="utf-8"),
                )
            )
        if path == "/api/status":
            return self.reply(dict(app="checkmate", online=model.available()))
        name = "index.html" if path == "/" else path[1:]
        file = BASE / "static" / name
        if Path(name).name == name and file.suffix in TYPES and file.is_file():
            return self.reply(file.read_bytes(), TYPES[file.suffix])
        self.reply({}, code=404)

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type() != "application/json":
            return self.reply({}, code=403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 12 * 1024**2:
                raise ValueError("请求过大或内容为空。")
            data = json.loads(self.rfile.read(length))
            result = api(self.path, data)
        except (TypeError, KeyError, AttributeError, json.JSONDecodeError, UnicodeDecodeError):
            return self.reply(dict(error="请求格式有误，请重新选择材料。"), code=400)
        except ValueError as error:
            return self.reply(dict(error=str(error)), code=400)
        self.reply(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--course-dir", type=Path, help="预载指定目录中本课程的任务书和模板")
    parser.add_argument("--port", type=int, default=18764)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE or not args.open:
            raise
        # Reopen an existing local instance on a second double-click.
        url = f"http://127.0.0.1:{args.port}/"
        try:
            with model.LOCAL.open(url + "api/status", timeout=2) as response:
                if json.loads(response.read(2048)).get("app") == "checkmate":
                    webbrowser.open(url)
                    raise SystemExit(0)
        except (OSError, ValueError, AttributeError):
            pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.sources = course_sources(args.course_dir)
    url = f"http://127.0.0.1:{server.server_port}/"
    print("CheckMate  " + url + "  按 Ctrl+C 停止", flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
