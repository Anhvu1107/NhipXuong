# Đối chiếu 8 mốc và kịch bản bảo vệ

**Đề tài** — Nghiên cứu và xây dựng hệ thống điều độ sản xuất linh hoạt đa máy có xét sự cố thiết bị và độ ổn định của lịch.

Đây là bảng đối chiếu theo đề cương tám tuần. Các mốc mô tả phạm vi công việc, không phải nhật ký cho thấy đã làm việc tám tuần tại một doanh nghiệp. Theo lựa chọn của người dùng, bước khảo sát và đối chiếu thực địa dùng quy trình giả định và dữ liệu mô phỏng. [Đề cương ban đầu](https://github.com/Anhvu1107/NhipXuong/blob/6b9fb290948771b0203f3b80029770f6e4b77d89/docs/DE-CUONG.md) được giữ trong lịch sử Git.

| Mốc | Kết quả | Bằng chứng |
| --- | --- | --- |
| 1. Nghiệp vụ | Đã mô hình hóa quy trình, từ điển, quy tắc tạm dừng và tiếp tục. Chưa xác nhận tại xưởng. | [Quy trình và giả định](NGHIEP-VU.md) |
| 2. Tối ưu hai lượt | Trước tiên giảm số đơn trễ, sau khi chứng minh tối ưu mới khóa và giảm điểm. Kiểm tra mốc đúng hạn, trễ một phút, hết giờ và 12 lô vét cạn. | [Mã giải](../factory/engine.py), [kiểm thử](../tests/test_engine.py) |
| 3. Chính sách điều độ | EDD, SPT, chỉ dời muộn theo thứ tự cũ, CP-SAT theo điểm và CP-SAT hai lượt trên cùng lịch cha. | [So sánh](BAO-CAO.md), bảng trên trang Điều độ |
| 4. Lịch máy | Ca lặp hằng ngày, nghỉ, qua đêm và bảo trì theo máy. | [Lịch](../factory/calendar.py), [kiểm thử](../tests/test_calendar.py) |
| 5. Sự cố nối tiếp | Nhật ký thay đổi, phát lại chính xác, nhiều máy hỏng, cùng máy dừng tiếp, từ chối sự kiện đảo thứ tự. | [Nhật ký](../factory/journal.py), [kiểm thử sau khi mở lại](../tests/test_api.py) |
| 6. Phí thay đổi | Năm mức 0, 5, 15, 50, 100 cùng dữ liệu đầu vào, biểu đồ và trường hợp bất lợi. | [Biểu đồ](tradeoff.svg), [lịch gốc](../examples/decisions.json), [CSV](study.csv) |
| 7. Kiểm chứng | Mô phỏng 200 đơn, đối chiếu với quy tắc giữ thứ tự, nhiễu thời lượng, báo cáo sai lệch, phân vị 95 và cận tối ưu. Chưa có lịch thủ công do xưởng cung cấp. | [Báo cáo](BAO-CAO.md), [bộ chạy](../scripts/study.py) |
| 8. Phát hành | Hướng dẫn clone, kiểm thử trình duyệt, video thao tác, kịch bản phản biện và giới hạn. | [Phiên bản 1.0](https://github.com/Anhvu1107/NhipXuong/releases/tag/v1.0.0), [CI](https://github.com/Anhvu1107/NhipXuong/actions/workflows/ci.yml) |

## Diễn tập bảo vệ trong 7 phút

| Thời gian | Cách trình bày |
| --- | --- |
| 0–1 phút | Đặt câu hỏi một máy chấn hỏng có làm lỡ hạn cả lô hay không. Chỉ ra phần đã làm và phần còn được phép thay đổi. |
| 1–2 phút | Dùng lô 12, cho xem EDD và lịch CP-SAT đầu ca. Giải thích vì sao phải chọn cả máy lẫn thứ tự chạy. |
| 2–3 phút | Dừng U1 từ 09:30 đến 10:30. Tìm hai đoạn DH-108, mở đối chiếu và kiểm tra thời gian ngừng không tính vào CSV. |
| 3–4 phút | So sánh 2 đơn trễ tổng 20 phút với 1 đơn trễ 35 phút. Giải thích khi nào mỗi mục tiêu phù hợp. |
| 4–5 phút | Thêm C1 lúc 10:00 rồi phát lại nhật ký. Đổi sang lô mẫu ca đêm để kiểm tra khoảng cấm. |
| 5–6 phút | Trình diễn tab Thực nghiệm. Lọc theo cỡ lô, chuyển sang thời lượng dao động, chỉ ra trường hợp kết quả xấu đi. |
| 6–7 phút | Nêu giới hạn thời gian tìm kiếm, giả định tiếp tục sau dừng máy, dữ liệu tổng hợp và kế hoạch kiểm định ngoài thực tế. |

## Câu hỏi phản biện

**Tại sao không tối ưu tất cả chỉ số cùng lúc?** Các chỉ số có thể mâu thuẫn. Với 5 đơn seed 11, phương án điểm thấp nhất là 3 đơn trễ tổng 15 phút, phương án ít đơn trễ là 1 đơn trễ 75 phút. Tái lập bằng lệnh sau.

```sh
uv run --frozen python -c "from factory.samples import sample; from factory.engine import solve; r=solve(sample(11,5)); print(r.optimized.metrics); print(r.late_first.plan.metrics)"
```

**Làm gì nếu bộ giải hết giờ?** Giữ ứng viên hợp lệ tốt nhất theo đúng thứ tự ưu tiên. Nếu lượt một chưa chứng minh tối ưu thì không khóa kết quả như thể đã tối ưu. Phân biệt trạng thái từng lượt và cận dưới theo đúng đơn vị.

**Vì sao có thể phát lại chính xác nếu tìm kiếm bị giới hạn thời gian?** Nhật ký lưu quyết định gán máy và thời điểm, không phụ thuộc việc bộ giải có tìm lại cùng nghiệm hay không. Điểm cuối mỗi bước được dựng lại theo thời lượng và lịch dừng.

**Bộ kiểm tra có hoàn toàn độc lập không?** Kiểm tra viên không sử dụng biến, điểm hay trạng thái nội bộ của OR-Tools. Nó dùng chung phép hợp nhất khoảng thời gian với bộ lập lịch. Vì vậy cần kiểm tra trực tiếp khoảng cấm và nghiệm vét cạn trên bài nhỏ.

## Phân định đóng góp

Người dùng xác định yêu cầu đồ án, phạm vi tám mốc, lựa chọn dữ liệu mô phỏng và yêu cầu công khai. Codex đã triển khai mã, kiểm thử, chạy thử nghiệm, lập báo cáo và quay video theo yêu cầu. Không có khảo sát doanh nghiệp, dữ liệu khách hàng hay xác nhận của giảng viên. Khi dùng trong học phần, ghi đúng các phần tự thực hiện, công cụ đã dùng và quy định của cơ sở đào tạo.
