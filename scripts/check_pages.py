"""Exercise the Pages artifact or a deployed URL as an anonymous visitor."""

import argparse
from contextlib import contextmanager, nullcontext
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Pages(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "web/site"), **kwargs)

    def do_GET(self):
        if not self.path.startswith("/NhipXuong/"):
            self.send_error(404)
            return
        self.path = self.path.removeprefix("/NhipXuong")
        super().do_GET()

    def log_message(self, *args):
        pass


@contextmanager
def serve():
    with ThreadingHTTPServer(("127.0.0.1", 0), Pages) as http:
        worker = Thread(target=http.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}/NhipXuong/"
        finally:
            http.shutdown()
            worker.join(timeout=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    with nullcontext(args.url) if args.url else serve() as url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1040}, accept_downloads=True)
        failures = []
        urls = []

        def trace(req):
            urls.append(req.url)
            if req.method != "GET" or urlsplit(req.url).path.startswith("/api/"):
                failures.append(req.url)

        page.on("request", trace)
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.on("console", lambda m: print(m.type, m.text[:280]) if m.type == "error" else None)
        page.on(
            "response",
            lambda r: failures.append(f"{r.status} {r.url}") if r.status >= 400 else None,
        )

        def click(name):
            page.get_by_role("button", name=name, exact=True).click(timeout=10000)

        def wait_result(selector):
            page.wait_for_selector(selector + ", [role=alert]", state="visible", timeout=90000)
            if page.locator("[role=alert]").count():
                raise AssertionError(
                    (page.locator("[role=alert]").first.inner_text(), failures, urls[-7:])
                )

        page.goto(url, wait_until="domcontentloaded", timeout=80000)
        wait_result(".block")
        expect(page.locator(".block")).to_have_count(29)
        page.evaluate("document.fonts.ready")
        if args.capture:
            page.screenshot(path=args.capture)
        click("Mô phỏng sự cố")
        click("Xếp lại lịch")
        wait_result(".stop")
        print("Incident:", page.locator(".solver").inner_text()[:145])
        assert any(".wasm" in x for x in urls), urls[-6:]
        expect(page.locator(".compare tbody tr")).to_have_count(5)
        click("Ít đơn trễ")
        with page.expect_download() as dl:
            click("Xuất CSV")
        assert "active_min" in dl.value.path().read_text(encoding="utf-8-sig")
        click("Mô phỏng sự cố")
        click("Xếp lại lịch")
        expect(page.locator(".stop")).to_have_count(2, timeout=30000)
        page.reload(wait_until="domcontentloaded", timeout=60000)
        wait_result(".stop")
        click("Phát lại nhật ký")
        expect(page.locator(".trail-items button")).to_have_count(3)
        click("Dữ liệu lô")
        page.get_by_label("Tên lô").fill("Lô thử trên web")
        page.get_by_label("Hạn giao", exact=False).fill("220")
        click("Lập lịch mới")
        wait_result(".block")
        expect(page.locator(".hero")).to_contain_text("Lô thử trên web")
        print("Edit:", page.locator(".solver").inner_text()[:145])
        click("Lịch sử")
        expect(page.locator("tbody tr")).to_have_count(4)
        click("Thực nghiệm")
        expect(page.locator(".experiments tbody tr")).to_have_count(5, timeout=30000)
        click("Thời lượng dao động ±20%")
        expect(page.locator(".experiments tbody tr").first).to_contain_text("68")
        other = browser.new_page(viewport={"width": 390, "height": 844})
        other.goto(url, wait_until="domcontentloaded", timeout=60000)
        expect(other.locator(".block")).to_have_count(29, timeout=30000)
        assert other.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        other.get_by_role("button", name="Lịch sử").click()
        expect(other.locator("tbody tr")).to_have_count(1)
        page.on("dialog", lambda d: d.accept())
        click("Đặt lại bản mẫu")
        expect(page.locator(".block")).to_have_count(29)
        click("Lịch sử")
        expect(page.locator("tbody tr")).to_have_count(1)
        assert not failures, failures
        print(
            "PASS: live CP-SAT, two events, CSV, replay, edit, study, session isolation, mobile, reset."
        )
        browser.close()


if __name__ == "__main__":
    main()
