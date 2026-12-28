# Phạm vi mô phỏng và quy trình nghiệp vụ

Chưa có khảo sát hiện trường, phỏng vấn điều độ viên hoặc nhật ký sản xuất thật. Toàn bộ lô trong repo do chương trình sinh. Tài liệu này mô tả quy trình được triển khai để thử nghiệm và những gì cần xác minh khi có đối tác.

## Một ca điều độ

```mermaid
flowchart TD
 A[Tiếp nhận đơn, máy và thời gian] --> B{Dữ liệu hợp lệ?}
 B -->|Sai| A
 B -->|Đúng| C[So sánh EDD, SPT và hai mục tiêu CP-SAT]
 C --> D[Kiểm tra tính khả thi rồi lưu lịch đã chọn]
 D --> E{Máy dừng?}
 E -->|Có| F[Ghi mốc dừng và thời gian sửa]
 F --> G[Giữ việc đã bắt đầu, tính lại giờ kết thúc]
 G --> H[So sánh thêm phương án giữ thứ tự]
 H --> D
 E -->|Không| I[Xuất các đoạn làm việc và đối chiếu hạn giao]
 D --> J[Phát lại nhật ký quyết định]
```

Một điều độ viên nhập lô và chọn mục tiêu trước khi lập lịch. Khi có sự cố, điều độ viên tạo phiên bản con trên lịch đã chốt, xem danh sách thay đổi và có thể tạo nhánh khác từ bản cũ. Phiên bản dùng cho bước tiếp theo được xác định bởi ô **Chốt lịch theo** lúc lập lịch. Các nút trên biểu đồ chỉ thay đổi phương án đang xem và xuất CSV.

## Từ điển dữ liệu

| Trường | Đơn vị và ý nghĩa | Kiểm tra |
| --- | --- | --- |
| `machines` | Mã và tên các máy song song | 1–12 máy |
| `jobs[].id`, `name` | Mã đơn và nhãn sản phẩm | Mã không trùng, tên tối đa 60 ký tự |
| `release`, `due` | Phút tính từ 08:00 ngày đầu | Sẵn sàng 0–10.080, hạn 1–10.080 |
| `weight` | Hệ số của phút trễ | Số nguyên từ 1 đến 5 |
| `steps[].times` | Ánh xạ mã máy sang số phút gia công | Ít nhất một máy đã khai báo, 1–1.440 phút |
| `shifts[]`, `breaks[]` | Ca và giờ nghỉ lặp hằng ngày, gồm `start` và `duration` | Mốc 0–1.439, dài 1–1.440 phút |
| `maintenance[]` | Bảo trì một lần với `machine`, `at`, `duration` | Mốc không quá 10.080, tối đa 30 lần |
| `incident` | Máy hỏng, phút xảy ra và số phút sửa | Trong thời gian lịch cha còn hiệu lực, không lùi về trước sự cố gần nhất |
| `priority` | Chốt lịch theo điểm hoặc số đơn trễ | `cost` hoặc `late_jobs` |
| `penalty` | Số điểm trên mỗi bước chưa chạy phải thay đổi | 0–100, mặc định 15 |
| `switches`, `shifts`, `changes` trong kết quả | Tổng bước đổi máy, đổi giờ, đổi một trong hai | Cùng đổi máy và giờ chỉ tính một lần trong `changes` |

## Giả định và cách xác minh

| Giả định mô phỏng | Đã kiểm chứng trong phần mềm | Xác nhận tại xưởng còn thiếu |
| --- | --- | --- |
| Hỏng máy giữa chừng vẫn giữ sản phẩm dở dang | Kiểm thử tạm dừng, sửa xong chạy tiếp, trùng giờ nghỉ và lặp sự cố | Hỏi riêng từng quy trình có phải loại phôi, kiểm định lại hay làm từ đầu |
| Ca làm và nghỉ giống nhau cho toàn xưởng | Có ca qua đêm, nghỉ hằng ngày và bảo trì riêng theo máy | Lấy lịch tuần, ngày lễ, ngoại lệ theo tổ, danh sách nhân lực |
| Thời gian sửa biết ngay ở thời điểm báo | Mô phỏng các khoảng sửa chồng nhau | Đối chiếu giờ báo, giờ sửa dự kiến và giờ thực sự chạy lại |
| Thời lượng từng bước độc lập với công việc ngay trước đó | Có bài thử dao động thời lượng | Đo thời gian đổi khuôn, làm sạch, chờ vật tư và vận chuyển |
| Phí đổi lịch 15 điểm phù hợp để nghiên cứu | Đã quét năm mức, báo cáo riêng số máy và giờ đổi | Xác định chi phí thật qua số lệnh phải in lại, điều chuyển và phụ phí giao trễ |
| Giữ thứ tự là đại diện đơn giản của cách sửa lịch thủ công | Quy tắc chỉ dời muộn, giữ máy và thứ tự | Cần lịch do người điều độ chốt tại đúng thời điểm, tránh dùng thông tin biết sau sự cố |

## Khi có dữ liệu thật

Chỉ khi được phép, tạo mã thay thế cho đơn và máy tại xưởng, bỏ tên khách hàng, địa chỉ và ghi chú tự do. Dùng thời gian tương đối, tách bảng đối chiếu mã khỏi repo. Lưu bản nhập riêng dưới `data/`, đã được Git bỏ qua. Giao diện lưu nguyên nội dung lô trong SQLite nên phải loại thông tin nhận diện trước khi nhập.

Lưu lịch người điều độ đã biết trước sự cố, phương án thủ công sau sự cố, nhật ký thời lượng thực và các quyết định thay đổi. Khóa phần đã chạy ở cùng mốc, chạy lại các phương án bằng cùng dữ kiện, rồi báo cáo thành nhóm độc lập với mô phỏng. Không dùng số liệu của bản này làm cam kết giao hàng hoặc điều khiển máy.
