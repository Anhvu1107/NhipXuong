> **Kết quả lưu trữ của phiên bản 0.1.** Dùng commit `6b9fb29` nếu muốn tái lập đúng bộ giải cũ. Xem [báo cáo 1.0](BAO-CAO.md) cho bảng so sánh năm phương án.

# So sánh lịch ưu tiên hạn giao và lịch CP-SAT

**Câu hỏi nghiên cứu** — Trong cùng điều kiện máy, đơn hàng và lịch sử, mô hình có giảm được độ trễ trong 1 giây tìm kiếm hay không? Mức cải thiện có còn giữ được khi phải tôn trọng các công đoạn đã chạy?

## Thiết kế

- [Bộ sinh](../factory/samples.py) tạo 10 lô cho mỗi cỡ 5, 8 và 12 đơn với seed 10–19. Mỗi đơn qua cắt, chấn, sau đó hàn hoặc sơn hoặc cả hai. Hai máy cắt và hai máy chấn có tốc độ khác nhau. Hàn và sơn mỗi loại chỉ có một máy.
- Mỗi lô chạy hai lần. Lần đầu lập lịch từ đầu ca. Lần sau khóa các việc đã bắt đầu theo phương án đề xuất lần đầu và dừng U1 từ phút 90 đến phút 150. Hai thuật toán cùng nhận lịch sử đó. Đây là so sánh quyết định tại thời điểm máy hỏng. Nó không đo hai chính sách vận hành độc lập từ đầu ca đến cuối ca.
- [Tệp kết quả](experiment.csv) chứa 60 hàng, theo từng cặp. Python 3.11, Windows x64, OR-Tools 9.15.6755, một luồng tìm kiếm và seed bộ giải 11. Ngân sách 1.000 ms áp dụng cho tìm kiếm. Thời gian toàn hàm còn gồm dựng mô hình và kiểm định. Đồng hồ thực và nghiệm đồng hạng có thể làm kết quả giữa các lần chạy khác nhau.
- Số đơn trễ và phút trễ là tổng trên 10 lô trong mỗi hàng. Mức giảm điểm là trung vị của `100 × (1 − điểm đề xuất / điểm EDD)` theo từng lô. Điểm gồm cả ưu tiên và phí thay đổi như mô tả trong [mô hình](MO-HINH.md).

| Đơn mỗi lô | Sự cố | Đơn trễ EDD → đề xuất | Phút trễ EDD → đề xuất | Trung vị giảm điểm | Chứng minh tối ưu |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 5 | Không | 15 → 12 | 465 → 235 | 36,1% | 10/10 |
| 5 | Có | 24 → 22 | 849 → 838 | 1,7% | 10/10 |
| 8 | Không | 30 → 16 | 1.015 → 290 | 63,2% | 10/10 |
| 8 | Có | 39 → 26 | 1.160 → 960 | 15,7% | 10/10 |
| 12 | Không | 41 → 25 | 1.590 → 1.255 | 38,6% | 4/10 |
| 12 | Có | 52 → 35 | 2.565 → 2.238 | 22,6% | 6/10 |

## Kết quả có thể bảo vệ

Trong 30 ca có sự cố, tổng số đơn trễ giảm từ 115 xuống 83, số phút trễ giảm từ 4.574 xuống 4.036. Trong cả 60 ca, số đơn trễ giảm ở 32 ca, giữ nguyên ở 27 và tăng ở 1. Có 50 lịch được chứng minh tối ưu theo hàm mục tiêu. 10 lịch còn lại đều là nghiệm khả thi ở cỡ 12 đơn.

**Phản ví dụ** — Với 5 đơn, seed 11 và chưa có sự cố, EDD làm trễ 2 đơn, tổng 115 phút. CP-SAT làm trễ 3 đơn, tổng 15 phút. Điểm giảm từ 1.430 xuống 395. Khi hợp đồng phạt theo số lần giao muộn, người điều độ có thể muốn chọn phương án khác. Đây là lý do cần thử mục tiêu tối thiểu hóa số đơn trễ trước, rồi mới tối thiểu hóa phút trễ.

Điểm của lịch đề xuất bị chặn trên bởi điểm EDD ngay trong mô hình. Vì vậy việc không thua về điểm đã được thiết kế sẵn. Giá trị cần quan sát là mức giảm, số đơn trễ, phút trễ, số thay đổi và cận dưới. Trong nhóm 5 đơn có sự cố, mức giảm điểm chỉ 1,7% theo trung vị.

## Tái lập

Tại thư mục gốc, chạy các lệnh dưới đây. Tệp mới tách biệt với kết quả lưu trong repo.

```sh
uv run --frozen python -m scripts.experiment --ms 1000 --out results.csv
uv run --frozen python -m scripts.experiment --ms 5000 --out results-5s.csv
```

Để so sánh thuần túy ngân sách tìm kiếm sau sự cố, cần giữ nguyên lịch gốc cho cả hai lần. Lệnh trên chạy lại cả lịch gốc nên có thể thay đổi lịch sử của ca sự cố. Khi viết báo cáo, nên lưu lịch gốc thành tệp cố định trước khi thay đổi ngân sách.

Dữ liệu tổng hợp có cùng cấu trúc máy, cùng loại sự cố, các cỡ lô dùng lại cùng dải seed. Chưa đủ căn cứ ngoại suy cho một xưởng thật hoặc khẳng định ưu thế với mọi chiến lược điều độ.
