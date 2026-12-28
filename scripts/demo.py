"""Record the real app with Vietnamese captions. Output contains only synthetic runs."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from scripts.smoke import serve

STYLE = """
#chapter{position:fixed;bottom:0;left:0;width:100%;height:86px;z-index:9999;
background:#131d32;color:white;display:flex;align-items:center;justify-content:center;
font:500 21px 'Be Vietnam Pro',sans-serif;gap:25px;pointer-events:none;border-top:3px solid #597eff}
#chapter strong{font-size:15px;letter-spacing:.5px;color:#93bcff}
#chapter span{border-left:1px solid #667da7;padding-left:25px}
body{padding-bottom:120px}
"""


def main():
    out = Path("recordings")
    out.mkdir(exist_ok=True)
    size = {"width": 1600, "height": 900}
    with (
        TemporaryDirectory() as temp,
        serve(Path(temp) / "demo.db") as base,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch()
        context = browser.new_context(viewport=size, record_video_dir=temp, record_video_size=size)
        page = context.new_page()
        page.goto(base)
        expect(page.locator(".block")).to_have_count(29)
        page.evaluate("document.fonts.ready")
        page.add_style_tag(content=STYLE)

        def caption(label, line, wait=4400):
            page.evaluate(
                """([tag,line])=>{
              document.getElementById('chapter')?.remove()
              const note=document.createElement('section')
              note.id='chapter'
              const title=document.createElement('strong'),text=document.createElement('span')
              title.textContent=tag
              text.textContent=line
              note.append(title,text)
              ;(document.querySelector('dialog[open]')||document.body).append(note)
            }""",
                [label, line],
            )
            page.mouse.move(1, 1)
            page.wait_for_timeout(wait)

        def click(name):
            control = page.get_by_role("button", name=name, exact=True)
            control.hover()
            page.wait_for_timeout(360)
            control.click()

        def scroll(selector, offset=24):
            page.locator(selector).first.evaluate(
                """(el,offset)=>window.scrollBy({top:el.getBoundingClientRect().top-offset,behavior:'smooth'})""",
                offset,
            )
            page.wait_for_timeout(600)

        caption(
            "01   /   LÔ MÔ PHỎNG", "8 đơn hàng qua 29 công đoạn. Mỗi màu đại diện cho một đơn."
        )
        click("Ưu tiên hạn giao (EDD)")
        caption(
            "02   /   LỊCH THAM CHIẾU",
            "Ưu tiên hạn giao khiến 4 đơn bị trễ. Lô hoàn tất lúc 14:10.",
        )
        click("CP-SAT")
        caption(
            "03   /   CHỌN MÁY VÀ GIỜ",
            "CP-SAT tìm được lịch giao đúng hạn cả 8 đơn, kết thúc sớm hơn 50 phút.",
        )
        click("Mô phỏng sự cố")
        caption(
            "04   /   MÁY HỎNG",
            "Lúc 09:30, máy chấn U1 dừng 60 phút. Hệ thống giữ nguyên phần đã làm.",
        )
        click("Xếp lại lịch")
        expect(page.locator(".stop")).to_be_visible()
        scroll(".metrics")
        caption(
            "05   /   XẾP LẠI LỊCH",
            "DH-108 tiếp tục sau khi sửa máy. Phương án mới có 2 đơn trễ, tổng cộng 20 phút.",
        )
        click("Ít đơn trễ")
        caption(
            "06   /   ĐỔI MỤC TIÊU",
            "Tối ưu hai lượt giữ được 7 đơn đúng hạn. Đơn còn lại trễ 35 phút.",
        )
        scroll(".compare")
        caption(
            "07   /   NĂM PHƯƠNG ÁN",
            "Cùng một sự cố, so sánh số đơn trễ, phút trễ và số công đoạn phải thay đổi.",
            5200,
        )
        scroll("header", 0)
        click("Mô phỏng sự cố")
        caption("08   /   SỰ CỐ THỨ HAI", "Máy cắt C1 dừng lúc 10:00, khi U1 vẫn đang sửa.")
        click("Xếp lại lịch")
        expect(page.locator(".stop")).to_have_count(2)
        scroll(".schedule")
        caption(
            "09   /   XỬ LÝ CHỒNG GIỜ",
            "Khoảng gạch chéo là lúc máy ngừng. Các công đoạn khác vẫn có thể chạy.",
        )
        scroll("header", 0)
        click("Phát lại nhật ký")
        expect(page.locator(".trail-items button")).to_have_count(3)
        caption(
            "10   /   TRUY VẾT",
            "Nhật ký dựng lại lịch từ các quyết định đổi máy, đổi giờ và đối chiếu với bản lưu.",
        )
        click("Dữ liệu lô")
        page.locator(".calendar summary").click()
        click("Mẫu ca đêm")
        scroll(".calendar")
        caption("11   /   CA ĐÊM", "Ca 22:00–06:00 có giờ nghỉ và lịch bảo trì riêng cho từng máy.")
        scroll("header", 0)
        click("Thực nghiệm")
        expect(page.locator(".experiments tbody tr")).to_have_count(5)
        caption(
            "12   /   24 LÔ MÔ PHỎNG",
            "Trong 200 đơn, ưu tiên số đơn trễ giảm từ 46 xuống 33 đơn nhưng tăng tổng phút trễ.",
            5600,
        )
        click("Thời lượng dao động ±20%")
        caption(
            "13   /   KIỂM TRA ĐỘ NHẠY",
            "Khi thời lượng thay đổi, số đơn trễ của phương án hai lượt tăng từ 33 lên 60.",
        )
        scroll(".trade")
        page.locator(".trade-grid button").last.click()
        caption(
            "14   /   ĐỘ ỔN ĐỊNH",
            "Tăng mức phạt để giữ lịch ổn định hơn có thể làm tăng độ trễ có trọng số.",
            5400,
        )
        video = page.video
        context.close()
        video.save_as(out / "NhipXuong.webm")
        browser.close()


if __name__ == "__main__":
    main()
