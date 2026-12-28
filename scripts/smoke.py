"""Run the built Vue app on an ephemeral port against an empty SQLite database."""

import argparse
import socket
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from playwright.sync_api import expect, sync_playwright

from factory.api import ROOT, make_app


@contextmanager
def serve(db: Path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        s = uvicorn.Server(uvicorn.Config(make_app(db), log_level="warning"))
        thread = threading.Thread(target=s.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if s.started:
                    break
                time.sleep(0.025)
            if not s.started:
                raise RuntimeError("Test server failed to start")
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            s.should_exit = True
            thread.join(timeout=5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capture", type=Path, help="Optional screenshot directory")
    out = ap.parse_args().capture
    if out:
        out.mkdir(exist_ok=True, parents=True)
    with (
        TemporaryDirectory() as tmp,
        serve(Path(tmp) / "qa.sqlite") as base,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base)

        def click(label):
            page.get_by_role("button", name=label, exact=True).click()

        expect(page.locator(".block")).to_have_count(29)
        page.evaluate("document.fonts.ready")
        if out:
            page.screenshot(path=out / "schedule.png")
        click("Ưu tiên hạn giao (EDD)")
        expect(page.locator(".metric").first).to_contain_text("4 / 8")
        click("CP-SAT")
        page.locator(".block").first.click()
        expect(page.locator(".detail")).to_be_visible()
        click("Bỏ chọn")
        click("Mô phỏng sự cố")
        click("Xếp lại lịch")
        expect(page.locator(".stop")).to_be_visible()
        page.mouse.move(1, 1)
        if out:
            page.screenshot(path=out / "incident.png")
        page.locator(".differences summary").click()
        expect(page.locator(".differences tbody tr").first).to_be_visible()
        with page.expect_download() as action:
            page.get_by_text("Xuất CSV").click()
        assert "active_min" in action.value.path().read_text(encoding="utf-8-sig")
        page.reload()
        expect(page.locator(".stop")).to_be_visible()
        click("Ít đơn trễ")
        expect(page.locator(".compare .picked")).to_contain_text("Ít đơn trễ")
        click("Việc ngắn (SPT)")
        click("Giữ thứ tự")
        click("Mô phỏng sự cố")
        page.get_by_label("Chốt lịch mới theo").select_option("late_jobs")
        page.get_by_label("Phạt mỗi thay đổi").select_option(label="50 điểm")
        click("Xếp lại lịch")
        expect(page.locator(".stop")).to_have_count(2, timeout=12000)
        click("Phát lại nhật ký")
        expect(page.locator(".trail-items button")).to_have_count(3)
        click("Về lịch trước")
        click("Về lịch gốc")
        expect(page.locator(".stop")).to_have_count(0)
        click("Dữ liệu lô")
        with page.expect_response("**/api/validate") as uploaded:
            page.locator("input[type=file]").set_input_files(ROOT / "examples/lo-12.json")
        assert uploaded.value.ok
        expect(page.locator(".edit-job")).to_be_visible()
        page.get_by_label("Tên lô").fill("Lô kiểm thử")
        click("Thêm đơn tương tự")
        expect(page.get_by_text("Đơn 9 / 9")).to_be_visible()
        click("Xóa đơn")
        page.get_by_label("Hạn giao", exact=False).fill("220")
        click("Lập lịch mới")
        expect(page.locator(".hero")).to_contain_text("Lô kiểm thử")
        click("Lịch sử")
        expect(page.locator("tbody tr")).to_have_count(4)
        page.get_by_text("Mở lịch", exact=True).last.click()
        expect(page.locator(".block")).to_have_count(29)
        page.set_viewport_size({"width": 390, "height": 844})
        for tab in ["Điều độ", "Dữ liệu lô", "Lịch sử"]:
            click(tab)
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        page.set_viewport_size({"width": 1440, "height": 1000})
        click("Dữ liệu lô")
        page.locator(".calendar summary").click()
        click("Mẫu ca đêm")
        click("Lập lịch mới")
        expect(page.locator(".band.rest").first).to_be_visible(timeout=12000)
        expect(page.locator(".band.maintenance").first).to_be_visible()
        expect(page.locator(".band.off").first).to_be_visible()
        click("Thực nghiệm")
        expect(page.locator(".experiments tbody tr")).to_have_count(5)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        assert not errors, errors
        browser.close()
        print("PASS: schedule, EDD, focus, incident, diff, export, restore, edit, history, mobile")


if __name__ == "__main__":
    main()
