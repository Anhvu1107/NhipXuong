# Dùng Nhịp Xưởng trên trình duyệt

[Mở ứng dụng](https://thaithanhpanel.shop/NhipXuong/). Lần đầu vào, bạn thấy ngay lô 12 gồm 8 đơn và 29 công đoạn. Chọn **Mô phỏng sự cố**, giữ nguyên máy U1 và chọn **Xếp lại lịch**. Khi bộ giải chạy xong, thử các nút phương án trên biểu đồ. Mỗi lần mô phỏng tạo một nhánh mới từ lịch đã chốt. Trang **Thực nghiệm** dùng dữ liệu tổng hợp cố định của báo cáo.

## Cách chạy

- GitHub Pages chỉ phục vụ nội dung tĩnh. Script [pages.py](../scripts/pages.py) tạo lịch ví dụ bằng bộ giải Python khi dựng trang và sao chép CSV thực nghiệm. Không lấy lịch từ SQLite của người phát triển.
- Trên trang web, [planner.ts](../web/src/demo/planner.ts) tạo lịch EDD, SPT và lịch giữ thứ tự, khóa phần đã làm và kiểm tra kết quả. [solver.ts](../web/src/demo/solver.ts) thực hiện hai mục tiêu CP-SAT bằng [cp-sat-wasm](https://github.com/Axelwickm/or-tools-wasm) trong Web Worker một luồng. Thư viện và [giấy phép](https://thaithanhpanel.shop/NhipXuong/solver/LICENSE.txt) được phục vụ cùng trang.
- Trình duyệt chỉ tải bộ giải khi tính lịch mới. Tốc độ thiết bị, thời gian tải và nghiệm đồng hạng có thể khiến kết quả giữa bản web và bản Python khác nhau. Trạng thái tối ưu trên giao diện cho biết bộ giải đã chứng minh được gì.
- [session.ts](../web/src/demo/session.ts) lưu lịch dùng thử vào sessionStorage, có thể giữ tạm trong bộ nhớ khi thiết bị chặn lưu trữ hoặc đã hết dung lượng. Tải lại trang có thể mất lịch trong trường hợp đó. Trang không gửi dữ liệu đơn hàng lên API. Để lưu và quản lý lâu dài, sử dụng bản FastAPI trên máy cá nhân.
- Nút **Phát lại nhật ký** trên web dựng lại lịch theo chuỗi phiên bản trong thẻ. Bản FastAPI có thêm nhật ký thay đổi trong SQLite, API và tài liệu OpenAPI. Thao tác xuất CSV ở cả hai bản chỉ ghi các đoạn thực sự làm việc.

## Dựng lại bản công khai

Tại thư mục gốc, với Node.js 24 và uv, chạy các lệnh sau.

```sh
uv sync --frozen --python 3.11
npm --prefix web ci
npm --prefix web run build:pages
uv run --frozen python -m scripts.pages
uv run --frozen playwright install chromium --only-shell
uv run --frozen python -m scripts.check_pages
```

Để xem trên máy cá nhân, chạy `uv run --frozen python -m http.server 8108 --bind 127.0.0.1 --directory web/site` rồi mở [127.0.0.1:8108](http://127.0.0.1:8108/). Để kiểm tra trang thật, chạy `uv run --frozen python -m scripts.check_pages --url https://thaithanhpanel.shop/NhipXuong/`.

[GitHub Actions](../.github/workflows/ci.yml) kiểm tra cả bản FastAPI và bản web, sau đó chỉ xuất bản thư mục `web/site` từ nhánh `main`. Các pull request chỉ được kiểm thử. Repo dùng nguồn Pages là GitHub Actions, không thay đổi cấu hình trang chủ hoặc DNS.
