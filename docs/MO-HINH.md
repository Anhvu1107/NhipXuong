# Mô hình điều độ và kiểm chứng

## Dữ liệu

Một đơn $j$ gồm một dãy công đoạn $i$, phút sẵn sàng $r_j$, hạn giao $d_j$ và trọng số $w_j$ từ 1 đến 5. Với công đoạn $i$, mỗi máy $m$ đủ điều kiện có thời lượng nguyên dương $p_{im}$. Các mốc tính bằng phút từ 08:00, khoảng thời gian có dạng $[s,e)$. Phút 60 là 09:00. Một công đoạn được phép bắt đầu đúng lúc công đoạn khác kết thúc.

Ví dụ rút gọn có thể nhập ở trang **Dữ liệu lô**.

```json
{
  "name": "Lô minh họa",
  "machines": {"C1": "Máy cắt 1", "C2": "Máy cắt 2", "U1": "Máy chấn"},
  "jobs": [{
    "id": "DH-1", "name": "Vỏ tủ", "release": 15, "due": 110, "weight": 2,
    "steps": [
      {"name": "Cắt", "times": {"C1": 45, "C2": 55}},
      {"name": "Chấn", "times": {"U1": 30}}
    ]
  }]
}
```

Mã đơn phải duy nhất. Mã đơn và máy dài 1–12 ký tự, bắt đầu bằng chữ cái in hoa ASCII, các ký tự tiếp theo có thể thêm số và dấu gạch ngang. Mỗi bước có ít nhất một máy đã khai báo. Tối đa 32 đơn, 12 máy, 10 bước mỗi đơn và 100 bước tổng cộng. Thời lượng mỗi thao tác tối đa 1.440 phút. Hạn giao từ 1 đến 10.080 phút. Đơn có thể được phát hành sau hạn giao để biểu diễn công việc tồn đọng.

## Chính sách lập lịch

**EDD có xét thời điểm chạy được.** Với mỗi đơn, chỉ xét công đoạn kế tiếp. Xếp các cặp công đoạn và máy theo bộ khóa tăng dần gồm thời điểm sớm nhất có thể chạy, hạn giao, trọng số lấy dấu âm, thời điểm kết thúc, mã đơn, mã máy. Chọn phần tử đầu, cập nhật thời điểm rảnh và lặp. Độ phức tạp của bản tham chiếu xấp xỉ $O(NJM)$ với $N$ công đoạn, $J$ đơn và $M$ máy.

**SPT.** Xét cùng thời điểm chạy sớm nhất như EDD, sau đó ưu tiên thời lượng ngắn, hạn gần, trọng số lớn, rồi mã đơn và máy.

**Giữ thứ tự.** Duyệt thứ tự bắt đầu trong lịch cha. Giữ nguyên máy và không kéo sớm hơn giờ cũ. Chỉ đẩy muộn khi cần chờ máy, công đoạn trước hoặc khoảng cấm. Quy tắc này chỉ áp dụng khi đã có lịch cha.

**CP-SAT.** Cho mỗi bước chưa chạy, tạo một biến bắt đầu $s_i$, một biến kết thúc $e_i$ và các biến nhị phân $x_{im}$. Các khoảng tùy chọn dùng chung hai mốc thời gian. Khoảng trên máy $m$ chỉ có hiệu lực khi $x_{im}=1$.

- Mỗi bước chọn đúng một máy đủ điều kiện. Khi được chọn, $e_i=s_i+p_{im}$.
- Bước đầu tiên chạy từ lúc đơn sẵn sàng trở đi. Mỗi bước tiếp theo phải đợi bước trước kết thúc.
- Ràng buộc `NoOverlap` trên mỗi máy bao gồm cả các khoảng đã cố định.
- Với $C_j$ là giờ hoàn thành bước cuối của đơn, đặt $T_j=\max(0,C_j-d_j)$ và $C_{max}=\max_j C_j$.
- $D$ đếm các bước chưa chạy có thay đổi máy hoặc mốc bắt đầu so với lịch gốc. Đổi cả hai chỉ tính một lần. Ở lịch đầu, $D=0$.

Hàm mục tiêu cần cực tiểu hóa là

$$
F=10\sum_j w_j T_j+C_{max}+\lambda D.
$$

Hệ số $\lambda$ từ 0 đến 100, mặc định 15. Khi đó một phút trễ của đơn trọng số 3 có giá bằng hai thay đổi phân công. Chế độ tối ưu điểm dùng ứng viên có điểm thấp nhất trong EDD, SPT và giữ thứ tự làm gợi ý và cận trên. Nếu hết thời gian, chỉ nhận một nghiệm mới không kém ứng viên tốt nhất theo mục tiêu đã chọn.

**Hai lượt.** Biến nhị phân $z_j$ bằng 1 khi $T_j>0$ và bằng 0 khi $T_j=0$. Lượt một tối thiểu hóa $\sum_j z_j$. Không dùng cận điểm của EDD cho lượt này. Nếu chứng minh được số đơn trễ tối thiểu, khóa giá trị đó và dùng thời gian còn lại để tối thiểu $F$. Trường hợp không đủ thời gian, giữ ứng viên tốt nhất theo cặp (số đơn trễ, điểm). Nhãn OPTIMAL cho chế độ này đòi hỏi cả hai lượt đều OPTIMAL. Mỗi chế độ có một ngân sách tìm kiếm riêng. Trạng thái SKIPPED chỉ lượt không chạy và UNKNOWN chỉ lượt không có nghiệm kịp thời.

## Lịch máy

Mỗi ca và khoảng nghỉ lặp sau 1.440 phút, lấy mốc 0 ở 08:00. Ca bắt đầu tại phút 840 dài 480 phút tương ứng 22:00–06:00. Hợp các ca trước khi loại giờ nghỉ, bảo trì và các sự cố theo máy. Không khai báo ca đồng nghĩa làm liên tục. Từ một khoảng mở $[a,b)$ và thời lượng $d$, các giờ bắt đầu hợp lệ là số nguyên từ $a$ đến $b-d$. Nếu mọi máy đều không có khung đủ dài, API trả lỗi 422.

Miền tìm kiếm dùng mốc muộn nhất trong lịch cha, giờ sẵn sàng, sửa xong và bảo trì xong, cộng tổng thời lượng dài nhất cho từng bước. Có ca hoặc nghỉ lặp lại thì cộng thêm một ngày chờ cho mỗi bước. Đây là cận an toàn cho một chuỗi được làm tuần tự sau các ngoại lệ một lần. Bước mới phải làm liên tục. Bước đang làm bị hỏng được tách qua các khoảng dừng và chạy tiếp ngay khi có thể.

## Máy dừng

Gọi $a$ là thời điểm máy dừng trong $h$ phút. Lịch gốc là trường `result.optimized` của lần chạy cha.

| Tình huống lúc $a$ | Quy tắc |
| --- | --- |
| Bước đã kết thúc, kể cả kết thúc đúng $a$ | Giữ nguyên |
| Đang thực hiện ở máy khác | Giữ nguyên toàn bộ bước |
| Đang thực hiện trên máy hỏng | Cố định máy và thời điểm bắt đầu, tích lũy lại số phút hoạt động từ đầu bước trên các khoảng mở. Tách thành nhiều đoạn gia công khi hiển thị và xuất CSV. |
| Bước có giờ bắt đầu cũ từ $a$ trở đi | Có thể dời hoặc chuyển máy đủ điều kiện, giờ mới không sớm hơn $a$. Nếu dùng máy hỏng phải đợi tới $a+h$. |

Dữ liệu gốc không bị ghi đè. Hai máy có thể hỏng cùng lúc. Hai khoảng dừng chồng trên cùng máy được hợp nhất, không đếm trùng. Mỗi sự cố mới thuộc một phiên bản con. HTTP 409 được trả nếu lùi thời điểm hoặc trùng đúng máy và mốc bắt đầu. Muốn sửa quá khứ, mở phiên bản trước sự cố và tạo nhánh khác.

## Kiểm chứng

[Trình kiểm tra](../factory/audit.py) duyệt lại tập công đoạn, thứ tự theo đơn, mốc sẵn sàng, máy hợp lệ, thời lượng hoạt động, phần đã khóa và xung đột theo máy. Trình này không gọi OR-Tools. Nó tính lại điểm từ lịch rồi mới cho phép lưu. Sắp xếp và kiểm tra theo máy cần tối đa $O(N\log N)$.

[Kiểm thử vét cạn](../tests/test_engine.py) xét 12 lô nhỏ, mỗi lô có 4 đơn một bước và 2 máy. Với mỗi lô, duyệt $2^4$ cách chọn máy và $4!$ thứ tự, tổng 384 tổ hợp, có thể trùng lịch. Đẩy sớm mỗi việc theo thứ tự đã chọn luôn bảo toàn hoặc cải thiện mục tiêu khi không có phí thay đổi. Bài thử này kiểm chứng giá trị tối ưu cho lớp con đó. Phần nhiều bước và gián đoạn được kiểm tra bằng các bất biến và tình huống biên.

| Trạng thái | Diễn giải |
| --- | --- |
| OPTIMAL | Đã chứng minh không có lịch tốt hơn trong mô hình. Có thể tồn tại nhiều lịch đồng điểm. |
| FEASIBLE | Có lịch hợp lệ, chưa khép khoảng cách giữa điểm và cận dưới. |
| FALLBACK | Hết thời gian mà chưa tìm được nghiệm CP-SAT. Dùng ứng viên quy tắc tốt nhất đã kiểm tra. |

## API cục bộ

| Phương thức và đường dẫn | Dữ liệu hoặc chức năng |
| --- | --- |
| GET `/api/example` | Lô mẫu |
| POST `/api/validate` | Kiểm tra một lô JSON, chưa lưu |
| POST `/api/runs` | `{"problem": <lô>, "budget_ms": 1500}` với ngân sách từ 100 đến 10.000 ms cho từng chế độ CP-SAT |
| GET `/api/runs?limit=20&offset=0` | Danh sách phiên bản mới nhất trước |
| GET `/api/runs/{id}` | Dữ liệu gốc và cả hai phương án |
| POST `/api/runs/{id}/incident` | `{"incident":{"machine":"U1","at":90,"duration":60},"budget_ms":1500}` |
| GET `/api/runs/{id}/schedule.csv?baseline=true` | Xuất EDD. Bỏ tham số để lấy lịch đã chốt. Có thể dùng `?policy=edd`, `spt`, `repair`, `cost` hoặc `late_jobs`. Chỉ số bước trong CSV bắt đầu từ 1, trong API bắt đầu từ 0. |
| GET `/api/runs/{id}/replay` | Dựng lại các phiên bản theo thứ tự, trả lịch và kết quả đối chiếu |
| GET `/api/study.csv` | 216 hàng dữ liệu tổng hợp của nghiên cứu |

Khi POST lịch hoặc sự cố có thể gửi thêm `"priority":"late_jobs"` và `"penalty":50`. Xem [từ điển](NGHIEP-VU.md). Trường `weighted_search` và `late_first` chứa lịch, trạng thái và cận dưới từng lượt. Cận của lượt một trong chế độ hai lượt tính theo số đơn. Trường `lower_bound` cấp kết quả là cận điểm, trả 0 nếu chưa thực hiện lượt tính điểm. Đọc `phases` để phân biệt chưa giải với đã chứng minh.

Mỗi bản ghi SQLite chứa ID, thời điểm UTC, tên lô, ID cha, điểm và dữ liệu JSON. Không giữ giao dịch ghi trong lúc tìm nghiệm. Bản ghi chỉ được thêm sau khi kiểm tra xong.

Bảng `decisions` được ghi cùng giao dịch với `runs`. Nút đầu chứa toàn bộ cặp máy và giờ bắt đầu. Mỗi nút tiếp theo lưu sự cố, phí, và chỉ những cặp thay đổi. Khi phát lại, chương trình duyệt từ gốc theo nhánh, dựng mốc kết thúc, kiểm tra từng lịch và đối chiếu công đoạn với bản chụp cuối. Với bản 0.1, dữ liệu thay đổi được suy từ ảnh chụp cũ. Đây là chức năng tái dựng lịch trên cơ sở dữ liệu còn nguyên, không thay thế sao lưu SQLite.
