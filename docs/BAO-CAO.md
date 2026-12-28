# Báo cáo thực nghiệm 1.0

**Câu hỏi** — Sau khi một máy dừng, ưu tiên số đơn trễ có làm giảm tổng phút trễ không? Cần thay bao nhiêu lệnh sản xuất để giảm trễ? Kết quả có ổn định khi thời lượng sai lệch?

Kết quả là mô phỏng. Ở mức phạt 15, chuyển từ tối ưu điểm sang ưu tiên số đơn trễ giúp thêm 13 đơn đúng hạn trên 200 đơn. Tổng số phút trễ tăng 500. Nếu thiếu dữ liệu về chi phí giao muộn, chưa thể chọn một phương án duy nhất cho mọi xưởng.

## Thiết kế

Lưu 24 lịch trước sự cố trong [decisions.json](../examples/decisions.json). Có ba cỡ 5, 8 và 12 đơn, mỗi cỡ có 8 seed từ 30 đến 37. Dải này tách khỏi các lô khảo sát ban đầu dùng seed 10–19. Seed chẵn dừng C1 ở phút 60, seed lẻ dừng U1 ở phút 90, cùng kéo dài 60 phút. Dữ liệu tái sử dụng seed giữa các cỡ nên các quan sát không hoàn toàn độc lập. Mỗi phương pháp nhận đúng cùng lịch cha và sự cố. Thử nghiệm chỉ đo quyết định sau sự cố, với lịch cha do CP-SAT lập.

Sau khi nhập [dữ liệu cố định](../examples/decisions.json), mỗi lô được đánh giá 9 lần theo chính sách và mức phạt. Có 5 mức phạt cho CP-SAT tối ưu điểm, cộng 4 phương án còn lại tại mức 15. Tổng số hàng là 24 × 9 = 216, tương ứng 24 lô độc lập theo thiết kế và 200 đơn trong mỗi phép so sánh. Không cộng lại số đơn của các phương án khác nhau. Các ca làm, bảo trì và nhiều sự cố được kiểm thử riêng, không đưa vào bảng này.

**Môi trường** — Windows x64, Python 3.11, OR-Tools 9.15.6755, một luồng tìm kiếm, seed bộ giải 11. Mỗi mục tiêu CP-SAT có 1.000 ms tìm kiếm. Chế độ hai lượt dùng chung giới hạn cho cả hai lượt. Quy tắc đơn giản không tìm kiếm. Các phương án đều phải qua kiểm tra độc lập.

## 1. So sánh cùng mức phạt 15

| Phương án | Đúng hạn / 200 | Trễ | Tổng phút trễ | Trễ có trọng số | Đổi máy | Đổi giờ | Đổi ít nhất một |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ưu tiên hạn giao (EDD) | 142 | 58 | 1.975 | 3.015 | 124 | 430 | 437 |
| Ưu tiên việc ngắn (SPT) | 136 | 64 | 3.125 | 4.700 | 110 | 432 | 437 |
| Giữ máy và thứ tự | 106 | 94 | 3.750 | 5.815 | 0 | 322 | 322 |
| CP-SAT theo điểm | 154 | 46 | 1.570 | 2.205 | 74 | 291 | 295 |
| CP-SAT ít đơn trễ trước | 167 | 33 | 2.070 | 3.160 | 72 | 277 | 280 |

Giữ thứ tự có thể phù hợp khi tổ sản xuất không thể chuyển máy. Trong phép thử này, chính sách đó giữ toàn bộ phân công máy nhưng trễ 94 đơn. Đây là quy tắc mô phỏng sửa lịch thủ công. Chưa có số đo về quyết định của người thật.

| Phương án | Trung vị (ms) | p95 (ms) | Khả thi | Chứng minh tối ưu | Khoảng cách lớn nhất |
| --- | ---: | ---: | ---: | ---: | ---: |
| EDD | 0,460 | 1,014 | 24/24 | — | — |
| SPT | 0,447 | 1,137 | 24/24 | — | — |
| Giữ thứ tự | 0,255 | 0,419 | 24/24 | — | — |
| Theo điểm | 36,525 | 753,376 | 24/24 | 23/24 | 25,704% |
| Ít đơn trễ trước | 39,408 | 221,135 | 24/24 | 24/24 | 0% |

`policy_ms` đo thời gian riêng của từng phương án gồm dựng và kiểm tra lịch, không tính chuẩn bị lịch cha dùng chung. p95 lấy phần tử thứ 23 trong 24 giá trị đã sắp tăng. `elapsed_ms` đo toàn lần gọi gồm cả những phương án tính chung nên không cộng theo dòng. Khoảng cách là 100 × (điểm − cận dưới) / điểm. Với hai lượt chỉ so sánh điểm khi đã chứng minh tối ưu số đơn trễ. Lô 12 đơn, seed 36, mức 15 có điểm 1.420 và cận dưới 1.055. Chưa biết khoảng cách thực sự đến tối ưu trong ca này.

## 2. Thay phí đổi lịch, giữ nguyên dữ liệu

![Biểu đồ số bước thay đổi và trễ có trọng số](tradeoff.svg)

| Phạt | Bước thay đổi | Trễ có trọng số | Đơn trễ | Tổng phút trễ | Tối ưu |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 411 | 2.195 | 46 | 1.560 | 24/24 |
| 5 | 298 | 2.195 | 45 | 1.560 | 24/24 |
| 15 | 295 | 2.205 | 46 | 1.570 | 23/24 |
| 50 | 241 | 2.321 | 46 | 1.692 | 23/24 |
| 100 | 216 | 2.532 | 51 | 1.902 | 23/24 |

Mức 5 loại được 113 thay đổi so với mức 0 mà giữ nguyên tổng trễ có trọng số. Ở mức 0, các lịch đồng điểm có thể khác số thay đổi. Không suy ra rằng 5 là mức tối ưu cho một xưởng thật. Tăng từ 5 lên 100 giảm thêm 82 thay đổi nhưng cộng 337 phút trễ có trọng số. Các mức dùng hàm điểm khác nhau nên bảng chỉ đối chiếu các đại lượng vật lý và số thay đổi. Trong 120 lượt quét, 117 lịch được chứng minh tối ưu. Cả ba trường hợp còn lại đều ở lô 12 đơn seed 36.

## 3. Mô phỏng sai lệch thời lượng

Với mỗi bước chưa chạy, sinh một hệ số nguyên từ 80 đến 120 phần trăm bằng bộ sinh có seed bằng seed lô cộng 2.000. Nhân thời lượng của máy đã chọn và làm tròn tới phút gần nhất. Các phương án dùng cùng hệ số cho cùng một bước. Giữ nguyên việc đã bắt đầu, thứ tự máy và công đoạn. Việc đến sau không được kéo sớm hơn giờ dự kiến. Nếu bước trước kéo dài thì dời phần sau. Cách này đánh giá một lần thực hiện giả lập cho mỗi lịch, chưa phải phân phối rủi ro qua nhiều lần lấy mẫu.

| Phương án | Sai lệch tuyệt đối trung bình (phút/bước) | Đúng hạn / 200 | Trễ | Tổng phút trễ |
| --- | ---: | ---: | ---: | ---: |
| EDD | 3,839 | 134 | 66 | 2.292 |
| SPT | 3,803 | 130 | 70 | 3.523 |
| Giữ thứ tự | 3,741 | 97 | 103 | 4.272 |
| Theo điểm | 3,756 | 132 | 68 | 1.904 |
| Ít đơn trễ trước | 3,758 | 140 | 60 | 2.438 |

Mỗi dòng tính trên 528 bước tương lai. **Kết quả bất lợi** xuất hiện ở CP-SAT theo điểm. Lịch ban đầu có ít hơn EDD 12 đơn trễ, nhưng khi thời lượng dao động lại trễ nhiều hơn EDD 2 đơn. Chứng minh tối ưu chỉ đúng với dữ liệu đầu vào đã khai báo. Không có quan sát tại xưởng để hiệu chỉnh mô hình dao động.

## Tái lập

```sh
uv run --frozen python -m scripts.study --ms 1000 --out results.csv
uv run --frozen python -m scripts.report results.csv --chart results.svg
```

[CSV gốc](study.csv) lưu từng ca, trạng thái từng lượt và cận dưới. [Mã chạy](../scripts/study.py) dùng lịch đã lưu trừ khi truyền `--freeze` để tạo lại toàn bộ lịch cha. Khi kiểm chứng kết quả nên giữ nguyên các lịch cha. Trạng thái và thời gian tìm kiếm có thể khác theo máy. Trang **Thực nghiệm** đọc CSV của bản phát hành, tách khỏi dữ liệu do người dùng nhập. [Báo cáo 0.1](THUC-NGHIEM.md) có 60 kịch bản cũ, không gộp vào báo cáo này.
