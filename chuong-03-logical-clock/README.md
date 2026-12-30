# Bài tập Chương 3: Logical Clock Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 3)

- **Ngôn ngữ / công nghệ:** Python 3, Java, or Go (Threads + Queues)
- **Yêu cầu:** 3 concurrent thread processes (P0, P1, P2) communicating via thread-safe queues with Lamport & Vector clocks.
- **Sản phẩm:** Executable source code, event execution log showing Lamport/Vector updates & conflicts.

Yêu cầu chi tiết trong slide bài giảng:

- Mỗi luồng chạy ngẫu nhiên: sự kiện cục bộ, gửi (kèm vector timestamp) hoặc nhận (merge theo max từng thành phần).
- Tự động ghi log khi vector nhận được xung đột đồng thời với vector cục bộ.
- Đồng bộ luồng **phải** dùng hàng đợi truyền thông điệp, không dùng biến chia sẻ toàn cục.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| Lamport Clock Update Mechanics | 25% | `_tick()`, `receive_event()` |
| Vector Clock Merge Logic | 35% | `receive_event()` |
| Concurrency Conflict Detection | 20% | `vectors_concurrent()`, dòng `CONFLICT DETECTED` |
| Code Quality & Logging Transparency | 20% | `execution_trace.log`, bộ kiểm thử |

## Kiến trúc

```mermaid
flowchart LR
    P0["P0<br/>Lamport + Vector[3]"]
    P1["P1<br/>Lamport + Vector[3]"]
    P2["P2<br/>Lamport + Vector[3]"]
    P0 <-->|inbox queue| P1
    P1 <-->|inbox queue| P2
    P2 <-->|inbox queue| P0
    P0 & P1 & P2 -->|output queue| O["Log"]
```

Mỗi luồng giữ đồng hồ riêng; dữ liệu chỉ đi qua `queue.Queue`.

| Sự kiện | Lamport | Vector (tiến trình i) |
|---|---|---|
| Cục bộ, gửi | `L = L + 1` | `V[i] = V[i] + 1` |
| Nhận | `L = max(L, L_msg) + 1` | `V[k] = max(V[k], V_msg[k])` với mọi k, sau đó `V[i] = V[i] + 1` |

**Phát hiện đồng thời:** `A || B` khi `A ≤ B` sai và `B ≤ A` cũng sai. Phép so sánh được làm trước khi merge, vì sau khi merge vector cục bộ luôn lớn hơn. Đồng hồ Lamport không phát hiện được điều này: `L(a) < L(b)` không suy ra `a` xảy ra trước `b`.

Khi kết thúc, mỗi luồng xử lý hết thông điệp còn trong hàng đợi rồi mới dừng, nên không mất thông điệp.

## Cài đặt và chạy

Cần Python 3.10 trở lên. Không cần cài thêm thư viện. Chạy từ thư mục gốc của repo; trên Windows thay `python3` bằng `python`.

```bash
cd chuong-03-logical-clock
python3 logical_clock_simulator.py --steps 8
python3 -m unittest -v
```

Tuỳ chọn: `--steps` số bước mỗi luồng, `--seed` hạt giống ngẫu nhiên, `--output FILE` lưu log. Thứ tự log có thể khác nhau giữa các lần chạy vì các luồng chạy đồng thời thật.

## Ảnh chụp màn hình

**Log cập nhật đồng hồ và xung đột**

![Log cập nhật đồng hồ và xung đột](images/terminal.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `logical_clock_simulator.py` | Chương trình mô phỏng |
| `test_logical_clock_simulator.py` | Kiểm thử tự động |
| `execution_trace.log` | Log một lần chạy |
