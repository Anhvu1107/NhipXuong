# Đề cương phát triển trong 8 tuần

**Tên đề tài đề xuất** — Nghiên cứu và xây dựng hệ thống điều độ sản xuất linh hoạt đa máy có xét sự cố thiết bị và độ ổn định của lịch.

**Người dùng chính** là điều độ viên xưởng gia công. Người này cần biết đơn nào có nguy cơ trễ, máy nào có thể thay thế và thay đổi nào phải thông báo cho tổ sản xuất. Đầu ra dự kiến gồm phần mềm, bộ dữ liệu ẩn danh, báo cáo thực nghiệm tái lập được và bản giải trình các giả định đã xác nhận với xưởng.

**Bản hiện tại** có hai phương án EDD và CP-SAT, một sự cố mỗi nhánh, kiểm định lịch, giao diện, lưu lịch sử và 60 kịch bản tổng hợp. Các mục bên dưới là phần phát triển tiếp theo. Hãy ghi riêng những thay đổi tự triển khai và kết quả thu thập ngoài thực tế.

## Việc đầu tiên — giảm số đơn trễ hay giảm số phút trễ?

Mở một nhánh `feature/late-orders-first`. Chạy lại phản ví dụ bằng lệnh sau.

```sh
uv run python -c "from factory.samples import sample; from factory.engine import solve; r=solve(sample(11,5)); print(r.baseline.metrics); print(r.optimized.metrics)"
```

Lịch hiện tại có 3 đơn trễ với tổng 15 phút. EDD có 2 đơn trễ với tổng 115 phút. Nếu mỗi lần giao muộn phát sinh một chuyến xe giao riêng, quản đốc có thể thích phương án thứ hai.

1. Thêm biến nhị phân trễ cho từng đơn, bằng 1 khi và chỉ khi thời điểm hoàn thành vượt hạn. Viết kiểm thử cho hai trường hợp bằng hạn và muộn đúng 1 phút.
2. Thêm chế độ giải hai lượt. Lượt một tối thiểu số đơn trễ. Khi đã chứng minh tối ưu, khóa con số đó rồi tối thiểu điểm cũ ở lượt hai với thời gian còn lại. Ghi rõ trạng thái nếu hết giờ ở từng lượt.
3. Điều chỉnh ràng buộc chặn trên theo EDD trong [engine.py](../factory/engine.py). Chặn điểm cũ có thể vô tình loại lịch ít đơn trễ hơn. Giữ phương án tốt nhất đã biết theo cặp (số đơn trễ, điểm) khi không kịp giải lượt hai.
4. Mở rộng bộ kiểm tra vét cạn và hiển thị hai kết quả cạnh nhau trên giao diện. **Điều kiện đạt** là khớp phép vét cạn trên 12 ca nhỏ, phản ví dụ có nhiều nhất 2 đơn trễ, lịch cũ vẫn mở được và không gắn nhãn tối ưu sai.

## Kế hoạch và tiêu chí nghiệm thu

| Tuần | Việc tự triển khai | Bằng chứng để bảo vệ |
| --- | --- | --- |
| 1 | Khảo sát quy trình thực tế. Xác minh có được tiếp tục công đoạn sau dừng máy hay phải làm lại. | Sơ đồ quy trình, từ điển dữ liệu, bảng giả định đã xác nhận và chưa xác nhận. |
| 2 | Triển khai mục tiêu hai lượt ở trên. | Kiểm thử biên, kết quả vét cạn, bảng so sánh số đơn và phút trễ. |
| 3 | Thêm quy tắc thời gian gia công ngắn nhất và phương án chỉ dời phần bị ảnh hưởng, giữ nguyên thứ tự máy. | So sánh bốn chính sách trên cùng lô, cùng lịch sử. |
| 4 | Bổ sung ca làm việc, nghỉ giữa ca và bảo trì định trước. | Tạo lịch qua đêm và kiểm tra không giao việc trong khoảng cấm. |
| 5 | Cho phép nhiều lần hỏng nối tiếp. Lưu sự kiện theo thời điểm và phục hồi trạng thái bằng cách chạy lại. | Kiểm thử hai máy hỏng chồng thời gian, một máy hỏng lần hai và sự kiện đến sai thứ tự. |
| 6 | Thử các mức phạt đổi lịch 0, 5, 15, 50 và 100 trên cùng lịch gốc. | Đồ thị đánh đổi giữa số công đoạn phải đổi và độ trễ có trọng số. Báo cáo cả trường hợp bất lợi. |
| 7 | Nếu được phép, nhập các lô thực đã bỏ thông tin khách hàng. Đối chiếu với lịch thủ công theo mốc ra quyết định thực tế. | Báo cáo độ lệch thời lượng, số đơn giao đúng hạn, khoảng cách tối ưu và thời gian p95. Tách riêng kết quả mô phỏng nếu chưa có dữ liệu thật. |
| 8 | Chốt phiên bản, chạy thử từ bản clone mới, diễn tập bảo vệ. | Tag phát hành, hướng dẫn tái lập, video demo, giới hạn và danh sách đóng góp cá nhân. |

## Quy tắc đánh giá

Chốt trước ngưỡng thời gian tìm kiếm cho mỗi phương án. Tách các lô dùng để chọn trọng số ra khỏi các lô kiểm tra. Mỗi ca có sự cố cần một lịch gốc cố định, chia sẻ giữa mọi phương pháp. Báo cáo trung vị và phân vị 95 của thời gian xử lý, tỷ lệ nghiệm khả thi, số đơn trễ, tổng phút trễ, phút trễ có trọng số và số lần chuyển máy riêng với đổi giờ. Không so trực tiếp điểm giữa hai cấu hình dùng hệ số phạt khác nhau.

## Ba câu hỏi hội đồng có thể đặt

- **Vì sao cần bộ giải nếu đã có EDD?** Dùng lô 12 để chỉ ra lựa chọn máy có thể thay đổi khả năng hoàn thành toàn chuỗi. Dùng nhóm 5 đơn có sự cố để minh họa khi mức cải thiện nhỏ.
- **Làm sao biết lịch dùng được?** Cố ý cho hai việc trùng máy, cho một việc chạy trước bước trước hoặc sửa phần đã làm. Chỉ rõ kiểm thử nào bác bỏ từng trường hợp.
- **Khi nào được nói tối ưu?** Đọc trạng thái và cận dưới. Nếu chỉ có nghiệm khả thi, báo cáo điểm hiện tại, cận dưới và giới hạn thời gian. Trình bày những ràng buộc thực tế đã lược bỏ.
