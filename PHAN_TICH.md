# Phân tích và thiết kế: hợp nhất nhật ký giao dịch vé

## 1. Input / Output

| Hàm | Đầu vào (kiểu dữ liệu) | Trả về khi hợp lệ | Trả về trong các bẫy |
|---|---|---|---|
| `merge_logs(log_a, log_b)` | `log_a`, `log_b`: `list[tuple[str, str, str, str]]`, mỗi tuple là `(thời_điểm, mã_giao_dịch, loại, mã_vé)`, đã xếp tăng dần theo `thời_điểm` (`"HH:MM:SS"`). | `tuple[list[tuple], int]`: `(merged, dropped)` — danh sách mới đã trộn đúng thứ tự thời điểm, không trùng mã giao dịch, kèm số bản ghi bị bỏ. | - **Bẫy 1 (Bản trùng):** giữ bản ghi xuất hiện trước, bỏ các bản ghi trùng mã giao dịch và tăng `dropped`.<br>- **Bẫy 2 (Cùng thời điểm, khác mã):** giữ cả hai, bản ghi của `log_a` đứng trước `log_b`.<br>- **Bẫy 3 (Một bên hết trước / rỗng):** phần còn lại vẫn qua bước lọc trùng; nếu 1 hoặc cả 2 rỗng trả `([], 0)` hoặc bản sao đã lọc trùng của bên còn lại, không báo lỗi.<br>- **Bẫy 5 (Không sửa đầu vào, nhanh):** `log_a` và `log_b` giữ nguyên; chạy ~31 ms với ~48.000 bản ghi/bên (< 2 giây). |
| `valid_tickets(log)` | `log`: `list[tuple[str, str, str, str]]` — nhật ký đã hợp nhất theo thứ tự thời điểm. | `tuple[list[str], list[str]]`: `(active, warnings)` — danh sách mã vé còn hiệu lực theo đúng thứ tự bán, và danh sách chuỗi cảnh báo theo thứ tự xuất hiện. | - **Bẫy 3 (Nhật ký rỗng):** trả `([], [])`.<br>- **Bẫy 4 (Giao dịch bất thường):**<br>  + Bán vé đang hiệu lực: giữ nguyên danh sách vé, thêm `"{time} {tx_id}: vé {ticket} đã bán"`.<br>  + Hủy vé chưa bán: giữ nguyên danh sách vé (không để âm/lỗi), thêm `"{time} {tx_id}: hủy vé {ticket} chưa bán"`.<br>  + Loại giao dịch lạ: giữ nguyên danh sách vé, thêm `"{time} {tx_id}: loại giao dịch lạ {tx_type}"`. |
| `report(log_a, log_b)` | `log_a`, `log_b`: `list[tuple[str, str, str, str]]` — nhật ký của hai máy chủ A và B. | `list[str]`: dòng đầu `"Giao dịch: <n> \| Bỏ trùng: <d> \| Vé còn hiệu lực: <k>"`, tiếp theo mỗi cảnh báo một dòng bắt đầu bằng `"Cảnh báo "`. | - **Bẫy 1–4:** số liệu tổng hợp và các dòng cảnh báo phản ánh chính xác kết quả từ `merge_logs` và `valid_tickets`.<br>- **Bẫy 3 (Cả hai rỗng):** trả `["Giao dịch: 0 \| Bỏ trùng: 0 \| Vé còn hiệu lực: 0"]`.<br>- **Bẫy 5:** không làm thay đổi `log_a` và `log_b`. |

## 2. Giải thuật `merge_logs`, cách bỏ trùng và lưu đồ

### Các bước giải thuật `merge_logs(log_a, log_b)`

- **B1:** Khởi tạo danh sách kết quả `merged = []`, tập hợp mã giao dịch đã gặp `seen_tx_ids = set()`, biến đếm `dropped = 0`, và hai chỉ số `i = 0`, `j = 0`.
- **B2:** Lặp khi `i < len(log_a)` **và** `j < len(log_b)`:
  - **B2.1 (Chọn bên):** Nếu `log_a[i][0] <= log_b[j][0]` thì chọn `record = log_a[i]` và tăng `i += 1`; ngược lại chọn `record = log_b[j]` và tăng `j += 1`. *(Dấu `<=` đảm bảo khi cùng thời điểm thì bản ghi của máy chủ A luôn đi trước máy chủ B.)*
  - **B2.2 (Bỏ trùng):** Lấy `tx_id = record[1]`. Nếu `tx_id in seen_tx_ids` thì tăng `dropped += 1`; ngược lại thêm `tx_id` vào `seen_tx_ids` và nối `record` vào `merged`.
- **B3 (Xả phần dư của `log_a`):** Lặp khi `i < len(log_a)`: lấy `record = log_a[i]`, `i += 1`, kiểm tra `record[1]` với `seen_tx_ids` tương tự B2.2 (nếu trùng tăng `dropped`, chưa trùng thì thêm vào `seen_tx_ids` và `merged`).
- **B4 (Xả phần dư của `log_b`):** Lặp khi `j < len(log_b)`: lấy `record = log_b[j]`, `j += 1`, kiểm tra `record[1]` với `seen_tx_ids` tương tự B2.2.
- **B5:** Trả về `(merged, dropped)`.

### Cách bỏ trùng và lý do không thể chỉ so với bản ghi ngay trước nó

- **Cách bỏ trùng:** Dùng cấu trúc `set` (`seen_tx_ids`) lưu toàn bộ `tx_id` đã chấp nhận vào `merged`. Mỗi lần lấy một bản ghi mới, kiểm tra `tx_id in seen_tx_ids` trong thời gian trung bình $O(1)$.
- **Vì sao không thể chỉ so bản ghi vừa lấy với `merged[-1]` (bản ghi đứng ngay trước nó)?**
  1. **Nhiều giao dịch khác nhau ở cùng một thời điểm:** Giả sử tại `07:00:09`, máy chủ A ghi `G02` rồi `G03`, còn máy chủ B cũng ghi `G02` (cùng thời điểm `07:00:09`). Vì điều kiện `<=` lấy hết các bản ghi của A ở mốc `07:00:09` trước, thứ tự lấy sẽ là: `G02` (từ A) → `G03` (từ A) → `G02` (từ B). Khi xét `G02` của B, bản ghi đứng ngay trước nó trong `merged` là `G03` chứ không phải `G02`. Nếu chỉ so với `merged[-1]` thì sẽ **lọt bản trùng `G02`**.
  2. **Trùng mã ở hai thời điểm khác nhau (lệch đồng hồ hoặc ghi lặp cách quãng):** Nếu một mã giao dịch bị ghi lặp ở hai mốc thời gian có giao dịch khác xen giữa, bản trùng sẽ không đứng cạnh nhau nên phép so sánh kề nhau hoàn toàn thất bại.

### Lưu đồ giải thuật `merge_logs`

```mermaid
flowchart TD
    Start(["Bắt đầu: log_a, log_b"]) --> Init["merged=[], seen=set(), dropped=0, i=0, j=0"]
    Init --> Cond1{"i < len(log_a) và j < len(log_b)?"}
    Cond1 -- Đúng --> Compare{"log_a[i][0] <= log_b[j][0]?"}
    Compare -- Đúng --> TakeA["record = log_a[i]; i += 1"]
    Compare -- Sai --> TakeB["record = log_b[j]; j += 1"]
    TakeA --> Dup1{"record[1] in seen?"}
    TakeB --> Dup1
    Dup1 -- Đúng --> Inc1["dropped += 1"] --> Cond1
    Dup1 -- Sai --> Add1["seen.add(record[1]); merged.append(record)"] --> Cond1

    Cond1 -- Sai --> CondA{"i < len(log_a)?"}
    CondA -- Đúng --> RemA["record = log_a[i]; i += 1"] --> DupA{"record[1] in seen?"}
    DupA -- Đúng --> IncA["dropped += 1"] --> CondA
    DupA -- Sai --> AddA["seen.add(record[1]); merged.append(record)"] --> CondA

    CondA -- Sai --> CondB{"j < len(log_b)?"}
    CondB -- Đúng --> RemB["record = log_b[j]; j += 1"] --> DupB{"record[1] in seen?"}
    DupB -- Đúng --> IncB["dropped += 1"] --> CondB
    DupB -- Sai --> AddB["seen.add(record[1]); merged.append(record)"] --> CondB

    CondB -- Sai --> End(["Trả về (merged, dropped)"])
```

## 3. Chạy tay `merge_logs`

Dữ liệu kịch bản chạy thử:
- `log_a`: `[0] ("07:00:05", G01)`, `[1] ("07:00:09", G02)`, `[2] ("07:02:00", G04)`, `[3] ("07:05:30", G06)`
- `log_b`: `[0] ("07:00:05", G01)`, `[1] ("07:00:09", G03)`, `[2] ("07:02:00", G04)`, `[3] ("07:03:10", G05)`, `[4] ("07:07:00", G07)`

| i | j | Bản ghi lấy | Giữ / bỏ |
|---|---|---|---|
| 0 | 0 | `log_a[0]` = `("07:00:05", "G01", "bán", "V101")` (do `07:00:05 <= 07:00:05`, ưu tiên A) | **Giữ** (`seen = {G01}`, `i → 1`) |
| 1 | 0 | `log_b[0]` = `("07:00:05", "G01", "bán", "V101")` (do `07:00:09 > 07:00:05`) | **Bỏ** (`G01` đã có, `dropped = 1`, `j → 1`) |
| 1 | 1 | `log_a[1]` = `("07:00:09", "G02", "bán", "V102")` (do `07:00:09 <= 07:00:09`, ưu tiên A) | **Giữ** (`seen = {G01, G02}`, `i → 2`) |
| 2 | 1 | `log_b[1]` = `("07:00:09", "G03", "bán", "V103")` (do `07:02:00 > 07:00:09`) | **Giữ** (`seen = {G01, G02, G03}`, `j → 2`) |
| 2 | 2 | `log_a[2]` = `("07:02:00", "G04", "hủy", "V101")` (do `07:02:00 <= 07:02:00`, ưu tiên A) | **Giữ** (`seen = {G01..G04}`, `i → 3`) |
| 3 | 2 | `log_b[2]` = `("07:02:00", "G04", "hủy", "V101")` (do `07:05:30 > 07:02:00`) | **Bỏ** (`G04` đã có, `dropped = 2`, `j → 3`) |
| 3 | 3 | `log_b[3]` = `("07:03:10", "G05", "bán", "V102")` (do `07:05:30 > 07:03:10`) | **Giữ** (`seen = {G01..G05}`, `j → 4`) |
| 3 | 4 | `log_a[3]` = `("07:05:30", "G06", "hủy", "V109")` (do `07:05:30 <= 07:07:00`) | **Giữ** (`seen = {G01..G06}`, `i → 4`, hết `log_a`) |
| 4 | 4 | `log_b[4]` = `("07:07:00", "G07", "đổi", "V103")` (xả phần dư `log_b`) | **Giữ** (`seen = {G01..G07}`, `j → 5`, hết `log_b`) |

Kết quả cuối cùng: thứ tự mã giao dịch `[G01, G02, G03, G04, G05, G06, G07]`, `dropped = 2`.

## 4. Bộ dữ liệu thử

| Đầu vào | Kết quả mong đợi | Kết quả chạy thật |
|---|---|---|
| **T1 (Bẫy 1 — Bản trùng):** `log_a = [("07:00:05", "G01", "bán", "V101")]`, `log_b = [("07:00:05", "G01", "bán", "V101")]` | `merge_logs`: `([("07:00:05", "G01", "bán", "V101")], 1)`; `report`: `["Giao dịch: 1 \| Bỏ trùng: 1 \| Vé còn hiệu lực: 1"]` | `([("07:00:05", "G01", "bán", "V101")], 1)`; `["Giao dịch: 1 \| Bỏ trùng: 1 \| Vé còn hiệu lực: 1"]` (Khớp) |
| **T2 (Bẫy 2 — Cùng thời điểm, khác giao dịch):** `log_a = [("07:00:09", "G02", "bán", "V102")]`, `log_b = [("07:00:09", "G03", "bán", "V103")]` | `merge_logs`: thứ tự `["G02", "G03"]`, `dropped = 0` | `["G02", "G03"]`, `dropped = 0` (Khớp) |
| **T3 (Bẫy 3 — Một bên hết trước, phần dư có trùng):** `log_a = [("07:00:05", "G01", "bán", "V101")]`, `log_b = [("07:00:05", "G01", ...), ("07:01:00", "G02", ...), ("07:01:00", "G02", ...)]` | `merge_logs`: thứ tự `["G01", "G02"]`, `dropped = 2` | `["G01", "G02"]`, `dropped = 2` (Khớp) |
| **T4 (Bẫy 3 — Cả hai rỗng & một bên rỗng):** `report([], [])` và `merge_logs([], [("07:00:05", "G01", "bán", "V101")])` | `["Giao dịch: 0 \| Bỏ trùng: 0 \| Vé còn hiệu lực: 0"]` và `([("07:00:05", "G01", "bán", "V101")], 0)` | `["Giao dịch: 0 \| Bỏ trùng: 0 \| Vé còn hiệu lực: 0"]` và `([("07:00:05", "G01", "bán", "V101")], 0)` (Khớp) |
| **T5 (Bẫy 4 — Giao dịch bất thường):** `valid_tickets([("07:00:05", "G01", "bán", "V101"), ("07:01:00", "G02", "bán", "V101"), ("07:02:00", "G03", "hủy", "V999"), ("07:03:00", "G04", "đổi", "V101")])` | `active = ["V101"]`; 3 cảnh báo: `07:01:00 G02: vé V101 đã bán`, `07:02:00 G03: hủy vé V999 chưa bán`, `07:03:00 G04: loại giao dịch lạ đổi` | `(["V101"], ["07:01:00 G02: vé V101 đã bán", "07:02:00 G03: hủy vé V999 chưa bán", "07:03:00 G04: loại giao dịch lạ đổi"])` (Khớp) |
| **T6 (Bẫy 5 — Không sửa đầu vào & hiệu năng ~48.000 bản ghi/bên):** `len(a)=48121, len(b)=47980` (seed 17 như test) | `a`, `b` không đổi; `len(merged) + dropped == len(a) + len(b)`; thời gian < 2 giây | `merged=57670`, `dropped=38431` (tổng 96101), `unchanged=True`, thời gian **31.03 ms** (Khớp) |

## 5. Độ phức tạp

Gọi $n = \text{len}(\text{log\_a})$ và $m = \text{len}(\text{log\_b})$.

### 5.1. Hàm `merge_logs(log_a, log_b)`

- **Thời gian:** $O(n + m)$ trung bình. Mỗi vòng lặp tăng `i` hoặc `j` lên 1, nên tổng số bước đúng bằng $n + m$. Ở mỗi bước, phép tra cứu và thêm vào `set` (`seen_tx_ids`) tốn $O(1)$ trung bình, phép `append` vào `list` tốn $O(1)$ khấu hao.
- **Bộ nhớ phụ:** $O(n + m)$ để lưu danh sách kết quả `merged` (tối đa $n + m$ tham chiếu) và tập hợp `seen_tx_ids` (tối đa $n + m$ mã giao dịch duy nhất).
- **So với cách nối hai nhật ký rồi gọi `sorted` (`sorted(log_a + log_b, ...)`):**
  - Cách nối rồi `sorted` tốn $O((n + m) \log(n + m))$ thời gian (tệ hơn $O(n + m)$ khi dữ liệu lớn, vì bỏ phí tính chất đã sắp xếp sẵn của hai máy chủ), đồng thời vẫn phải tạo danh sách nối tạm `log_a + log_b` và duyệt thêm một lượt nữa để lọc trùng.
  - Cách trộn hai con trỏ tận dụng trực tiếp thứ tự có sẵn, đạt tuyến tính $O(n + m)$ và hoàn thành ~96.000 bản ghi chỉ trong ~31 ms.

### 5.2. Hàm `valid_tickets(log)`

Gọi $k = \text{len}(\text{log}) \le n + m$.

- **Cách lưu đã chọn (`dict` trong Python 3.7+):**
  - Trong Python 3.7 trở lên, `dict` **bảo toàn thứ tự chèn** (insertion order).
  - Kiểm tra `ticket_id in active_tickets`: $O(1)$ trung bình.
  - Thêm vé mới `active_tickets[ticket_id] = True`: $O(1)$ trung bình.
  - Hủy vé `del active_tickets[ticket_id]`: $O(1)$ trung bình mà vẫn giữ nguyên thứ tự bán của các vé còn lại.
  - Chuyển sang list ở cuối `list(active_tickets.keys())`: $O(k)$.
  - **Tổng độ phức tạp:** Thời gian **$O(k)$** (tức $O(n + m)$), bộ nhớ phụ **$O(k)$**.
- **So sánh nếu dùng `list` thông thường để lưu vé hiệu lực (và cách cải thiện):**
  - Nếu dùng `list` thuần: mỗi lần kiểm tra `ticket_id in active_list` hoặc xóa `active_list.remove(ticket_id)` đều tốn $O(k)$ vì phải duyệt tuyến tính và dồn phần tử. Khi có $k \approx 100.000$ giao dịch, tổng thời gian sẽ lên tới **$O(k^2)$** (hàng tỷ phép toán, chạy rất chậm).
  - Việc thay `list` bằng `dict` (bảng băm bảo toàn thứ tự chèn) chính là cách cải thiện tối ưu nhất trong Python chuẩn, hạ độ phức tạp từ $O(k^2)$ xuống $O(k)$ mà code vẫn gọn và dễ đọc.
