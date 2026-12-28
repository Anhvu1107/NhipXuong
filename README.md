# Nhịp Xưởng

**Điều độ sản xuất đa máy và tái lập lịch khi máy hỏng**

Lúc 09:30, máy chấn U1 dừng một giờ khi đang gia công đơn DH-108. Nếu tiếp tục ưu tiên hạn giao, 5 trong 8 đơn của lô mẫu bị trễ. Có thể chuyển những việc nào sang máy khác để giảm thiệt hại, trong khi vẫn giữ nguyên phần đã sản xuất?

Trong lần chạy mẫu, lịch CP-SAT giảm số đơn trễ xuống 2 và tổng trễ từ 90 xuống 20 phút. Đổi lại, 15 công đoạn chưa chạy phải đổi giờ bắt đầu hoặc đổi máy. Đây là kết quả mô phỏng với dữ liệu tổng hợp.

[Đề cương và việc cần làm](docs/DE-CUONG.md) · [Mô hình và kiểm chứng](docs/MO-HINH.md) · [60 kịch bản](docs/THUC-NGHIEM.md) · [Dữ liệu mẫu](examples/lo-12.json)

![Lịch điều độ sáu máy sau khi U1 dừng một giờ](docs/incident.png)

## Chạy trên Windows

Cần Node.js 24 kèm npm và [uv](https://docs.astral.sh/uv/). Lần đầu cần kết nối mạng để tải thư viện và Python 3.11 nếu máy chưa có.

1. Mở thư mục gốc của repo và nhấp đúp **run.bat**. Trình duyệt sẽ mở [127.0.0.1:8107](http://127.0.0.1:8107). Nhấn Ctrl+C trong cửa sổ lệnh khi muốn dừng.
2. Sau khi cập nhật mã giao diện, chạy ` .\run.bat build ` trong PowerShell để dựng lại.
3. Dữ liệu được lưu trong `data/history.sqlite3`. Có thể đặt biến môi trường `NHIP_DB` để chọn đường dẫn khác. Repo bỏ qua cơ sở dữ liệu cục bộ.

Hoặc chạy từng bước trên Windows, macOS hay Linux với Python 3.11.

```sh
uv sync --frozen --python 3.11
npm --prefix web ci
npm --prefix web run build
uv run --frozen uvicorn factory.api:app --host 127.0.0.1 --port 8107
```

Khi phát triển giao diện, mở thêm cửa sổ lệnh và chạy `npm --prefix web run dev`. Vite chuyển tiếp API tới cổng 8107.

## Demo trong ba phút

| Thao tác | Điều cần quan sát |
| --- | --- |
| Mở **Điều độ** trên cơ sở dữ liệu mới | Lô 12 có 8 đơn, 29 công đoạn và 6 máy. Chọn một thanh để xem quy trình của đơn đó. |
| Chuyển giữa **Ưu tiên hạn giao (EDD)** và **CP-SAT** | Lịch đầu tiên giảm từ 4 đơn trễ xuống 0. Lô kết thúc lúc 13:20 thay vì 14:10. |
| Chọn **Mô phỏng sự cố**, giữ U1, phút 90, thời lượng 60 | Bước chấn DH-108 bị tách làm hai đoạn. Máy ngừng trong khoảng gạch chéo. |
| Mở **Đối chiếu với lịch gốc** | Phân biệt công đoạn đang chạy bị ngắt với các việc chưa chạy đổi giờ hoặc máy. Chuyển sang EDD để đối chiếu cùng một sự cố. |
| Chọn **Xuất CSV** rồi **Lịch sử** | Tệp xuất theo phương án đang xem. Mỗi dòng là một đoạn làm việc liên tục. Hai phiên bản trước và sau sự cố cùng tồn tại. |
| Vào **Dữ liệu lô**, sửa hạn giao, thời lượng hoặc máy thay thế, chọn **Lập lịch mới** | Tạo một lịch gốc mới. Có thể nhập lại [lô mẫu](examples/lo-12.json) hoặc chọn **Lô mẫu** để bắt đầu lại. |

Khi đã có lịch sử, trang mở lần chạy mới nhất. Mỗi sự cố luôn xuất phát từ phương án CP-SAT của lịch gốc, kể cả khi đang xem EDD. Trong một nhánh sự cố, hai phương án đều được tính lại từ cùng phần sản xuất đã diễn ra. Các nghiệm đồng hạng hoặc chưa tối ưu có thể khác giữa các máy.

## Kiến trúc

```mermaid
flowchart LR
  UI[Vue 3 và TypeScript] --> API[FastAPI]
  API --> V[Pydantic]
  V --> EDD[Điều độ EDD]
  EDD -->|Lịch gợi ý và cận trên| CP[OR-Tools CP-SAT]
  EDD --> A[Kiểm tra độc lập]
  CP --> A
  A --> DB[(SQLite)]
  DB --> API
```

- [factory/engine.py](factory/engine.py) chọn máy, xếp thứ tự, khóa lịch sử và tìm lịch mới trong ngân sách thời gian.
- [factory/audit.py](factory/audit.py) kiểm lại từng lịch và tính điểm trực tiếp từ các khoảng thời gian.
- [factory/api.py](factory/api.py) lưu ảnh chụp dữ liệu theo phiên bản và xuất CSV. Xem [OpenAPI](http://127.0.0.1:8107/docs) khi ứng dụng đang chạy.
- [web/src](web/src) gồm biểu đồ Gantt theo máy, trình sửa đơn hàng, so sánh và lịch sử.

## Kiểm tra lại

```sh
uv run --frozen pytest -q
uv run --frozen ruff check factory scripts tests
uv run --frozen ruff format --check factory scripts tests
uv run --frozen playwright install chromium --only-shell
uv run --frozen python -m scripts.smoke
uv run --frozen python -m scripts.experiment --ms 1000 --out results.csv
```

Bài thử trình duyệt cần bản dựng trong `web/dist`. Nó dùng cổng ngẫu nhiên và SQLite tạm. [GitHub Actions](.github/workflows/ci.yml) chạy kiểm tra mã, kiểm thử, dựng Vue và thử luồng trình duyệt sau mỗi lần push hoặc mở pull request.

## Giới hạn

Bản nghiên cứu dành cho một người trên máy cá nhân. Mỗi nhánh xét một sự cố với thời gian sửa biết trước. Mô hình giả định sản xuất liên tục, thời lượng xác định và cho phép tiếp tục công việc bị ngắt. Chưa có lịch ca, giới hạn nhân công, thời gian đổi khuôn, xác thực người dùng hay điều khiển thiết bị. Chỉ mở dịch vụ ở địa chỉ loopback. Các hệ số phạt và dữ liệu cần được kiểm định tại xưởng trước khi áp dụng.
