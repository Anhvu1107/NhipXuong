# Nhịp Xưởng

[![Dùng thử Nhịp Xưởng trên web](docs/demo.svg)](https://thaithanhpanel.shop/NhipXuong/)

**[Mở bản dùng thử](https://thaithanhpanel.shop/NhipXuong/)** · Không cần tài khoản hay cài đặt. Chọn **Mô phỏng sự cố → Xếp lại lịch**, rồi thử **Ít đơn trễ** để xem đơn nào được ưu tiên. Lô mẫu được tính sẵn. Khi sửa lô hoặc báo hỏng máy, trình duyệt chạy CP-SAT trực tiếp. Lịch thử chỉ được giữ trong thẻ đang mở.

**Điều độ sản xuất đa máy và tái lập lịch khi thiết bị hỏng** · Phiên bản 1.0

[Video demo 77 giây](https://github.com/Anhvu1107/NhipXuong/releases/download/v1.0.0/NhipXuong-v1.0.0.mp4) · [Nghiệm thu 8 mốc](docs/DE-CUONG.md) · [Mô hình và API](docs/MO-HINH.md) · [Báo cáo thực nghiệm](docs/BAO-CAO.md) · [Kiểm thử](https://github.com/Anhvu1107/NhipXuong/actions/workflows/ci.yml)

Lúc 09:30, máy chấn U1 dừng một giờ khi đang làm đơn DH-108. Trong lô minh họa 8 đơn, quy tắc ưu tiên hạn giao làm trễ 5 đơn, tổng 90 phút. Bộ giải có hai cách xử lý.

| Quyết định | Đơn trễ | Tổng phút trễ | Công đoạn chưa chạy phải đổi |
| --- | ---: | ---: | ---: |
| Tối thiểu điểm gồm độ trễ, thời gian hoàn tất và phí thay đổi | 2 | 20 | 15 |
| Giảm số đơn trễ trước, sau đó giảm điểm | 1 | 35 | 8 |

Cả hai phương án giữ phần đã làm. Đơn cuối của phương án thứ hai phải đợi lâu hơn. Mọi số liệu trong repo là **mô phỏng**. [Giả định nghiệp vụ](docs/NGHIEP-VU.md) chưa được xác nhận tại xưởng.

![Dừng U1 và tái lập lịch](docs/incident.png)

## Bản web và bản cài trên máy

Bản web chạy trên GitHub Pages. Lần đầu tính lịch mới, trình duyệt cần tải bộ giải WebAssembly. Dùng trình duyệt hiện đại và chỉ nhập dữ liệu mô phỏng. Có thể xuất JSON lô hoặc CSV lịch trước khi đóng thẻ. **Đặt lại bản mẫu** xóa lịch của phiên hiện tại. [Chi tiết triển khai](docs/WEB.md).

Bản cài trên máy sử dụng FastAPI, OR-Tools Python và SQLite để lưu lịch lâu dài.

## Chạy trên Windows

Cài Node.js 24 kèm npm và [uv](https://docs.astral.sh/uv/). Nhấp đúp **run.bat** trong thư mục gốc. Lần đầu cần mạng để cài thư viện và Python 3.11 nếu máy chưa có. Sau khi cập nhật từ phiên bản cũ, chạy `.\run.bat build` trong PowerShell. Trình duyệt mở [127.0.0.1:8107](http://127.0.0.1:8107). Nhấn Ctrl+C trong cửa sổ lệnh để dừng.

Trên Windows, macOS hoặc Linux cũng có thể chạy từng bước.

```sh
git clone https://github.com/Anhvu1107/NhipXuong.git
cd NhipXuong
uv sync --frozen --python 3.11
npm --prefix web ci
npm --prefix web run build
uv run --frozen uvicorn factory.api:app --host 127.0.0.1 --port 8107
```

Để phát triển giao diện, chạy thêm `npm --prefix web run dev` trong cửa sổ lệnh thứ hai. Vite chuyển tiếp các yêu cầu API tới cổng 8107.

## Demo trong ba phút

1. Mở **Điều độ**. Nếu có dữ liệu cũ, vào **Dữ liệu lô → Lô mẫu → Lập lịch mới**. Thử chọn một thanh để xem quy trình đơn hàng. So sánh EDD với CP-SAT trước khi máy hỏng.
2. Chọn **Mô phỏng sự cố**, giữ U1, phút 90, dừng 60 phút, phí 15 và mục tiêu điểm thấp nhất. Xem hai đoạn của DH-108, đối chiếu các thay đổi, chọn **Ít đơn trễ** rồi xem bảng so sánh 5 phương án. **Xuất CSV** tải đúng phương án đang xem.
3. Mô phỏng tiếp C1 ở phút 120 trong 60 phút. Chọn **Phát lại nhật ký** để khôi phục và kiểm tra các quyết định. Lịch con luôn được tạo từ phương án đã chốt trên lịch cha. Đổi nút xem trên biểu đồ không thay đổi quyết định này.
4. Vào **Dữ liệu lô** để sửa hạn giao, ưu tiên, thời lượng, lựa chọn máy và lịch ca. Mở **Ca làm việc, giờ nghỉ và bảo trì → Mẫu ca đêm**. Mẫu chỉ thay lịch làm việc, giữ hạn giao để minh họa nguy cơ trễ. Có thể nhập [JSON lô mẫu](examples/lo-12.json).
5. Mở **Thực nghiệm**, lọc theo máy hoặc cỡ lô. Đổi từ kế hoạch sang mô phỏng thời lượng dao động ±20%. Thử năm mức phí thay đổi trên cùng đầu vào.

## Kết quả trên 24 lịch gốc

[216 phương án](docs/study.csv) được kiểm tra trên 24 lô gồm 200 đơn cho mỗi phương pháp. Ở mức phí 15, ưu tiên số đơn trễ giúp 167/200 đơn đúng hạn, so với 154/200 khi tối ưu điểm. Tổng thời gian trễ tăng từ 1.570 lên 2.070 phút. [Báo cáo](docs/BAO-CAO.md) ghi các trường hợp hết thời gian, kết quả bất lợi và cách tái lập.

![Biểu đồ đánh đổi giữa ổn định và độ trễ](docs/tradeoff.svg)

## Hệ thống

```mermaid
flowchart LR
  UI[Vue 3 và TypeScript] --> API[FastAPI]
  API --> V[Pydantic và lịch máy]
  V --> R[EDD, SPT, giữ thứ tự]
  R --> CP[CP-SAT theo điểm hoặc hai lượt]
  R --> A[Kiểm tra lịch]
  CP --> A
  A --> DB[(SQLite)]
  DB --> J[Phát lại quyết định]
  J --> A
```

| Thành phần | Trách nhiệm |
| --- | --- |
| [engine.py](factory/engine.py) | Chọn máy, xếp thứ tự, giải hai lượt và trả lịch dự phòng khi hết giờ |
| [calendar.py](factory/calendar.py) | Hợp nhất lịch dừng, ca đêm, bảo trì, giờ nghỉ và tách đoạn sản xuất |
| [audit.py](factory/audit.py) | Kiểm tra thứ tự, máy, thời lượng, xung đột và phần đã làm, tính lại các chỉ số |
| [journal.py](factory/journal.py) | Khôi phục từ lịch gốc và các thay đổi phân công mà không phải giải lại |
| [api.py](factory/api.py) | Lưu phiên bản và nhật ký trong cùng giao dịch, xuất CSV. [OpenAPI cục bộ](http://127.0.0.1:8107/docs) |
| [web/src](web/src) | Biểu đồ Gantt, trình biên tập lô và ca, lịch sử, bảng thực nghiệm tương tác |

## Tự kiểm tra

Sau khi dựng giao diện, chạy tại thư mục gốc.

```sh
uv run --frozen ruff check factory scripts tests
uv run --frozen ruff format --check factory scripts tests
uv run --frozen pytest -q
uv run --frozen playwright install chromium --only-shell
uv run --frozen python -m scripts.smoke
uv run --frozen python -m scripts.study --ms 1000 --out results.csv
uv run --frozen python -m scripts.report results.csv --chart results.svg
```

Lệnh `uv run --frozen python -m scripts.demo` quay lại kịch bản trình diễn có phụ đề vào `recordings/NhipXuong.webm`. Các bài thử trình duyệt và video dùng cơ sở dữ liệu tạm. [CI](.github/workflows/ci.yml) chạy kiểm thử và dựng giao diện trên Ubuntu.

## Phạm vi bản cài trên máy

Một người dùng tại một máy. Lịch và đầu vào được lưu cục bộ trong `data/history.sqlite3` hoặc tệp do biến `NHIP_DB` chỉ định. Có thể đọc lịch phiên bản 0.1, các lựa chọn mới chỉ xuất hiện đầy đủ khi lập lịch mới. Chưa có phân quyền, kết nối thiết bị, ràng buộc nhân công, thời gian đổi khuôn hoặc dự báo giờ sửa máy. Chỉ chạy trên loopback. Không gửi dữ liệu nhận diện khách hàng vào repo công khai.
