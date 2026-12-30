# Bài tập Chương 7: Client-Centric Session Proxy Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 7)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go
- **Yêu cầu:** Client proxy between client apps and 3 replicated stores (S1, S2, S3) tracking session vectors (V_read, V_write).
- **Sản phẩm:** Proxy & replica simulator code, stale-replica recovery trace, design report.

Yêu cầu chi tiết trong slide bài giảng:

1. Proxy tracks client session vectors (V_read, V_write).
2. Implement Monotonic Reads and Read-Your-Writes enforcement logic.
3. Simulate network delay/divergence across replicas S1, S2, S3.
4. Verify proxy stalls/fetches write sets when client routes to stale replica.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| Session Vector Tracking & Validation Logic | 40% | `SessionProxy` trong `session_proxy.py` |
| Monotonic Reads & Read-Your-Writes Enforcement | 30% | Kịch bản 1 và 2 |
| Stale Replica Write-Set Fetching & Recovery | 20% | Kịch bản 1, 2 và 4 |
| Code Documentation & Design Report | 10% | [DESIGN_REPORT.md](DESIGN_REPORT.md) |

## Kiến trúc

```mermaid
flowchart LR
    C["Client"] --> P["SessionProxy<br/>V_read, V_write theo từng client"]
    P --> S1 & S2 & S3
    S1 <-.->|lan truyền có trễ| S2
    S2 <-.->|lan truyền có trễ| S3
    S1 <-.->|lan truyền có trễ| S3
```

Trước khi đọc, proxy tính `required = max(V_read, V_write)` theo từng thành phần. Nếu bản sao được chọn chưa đạt `required`, proxy giữ yêu cầu lại, lấy các lần ghi còn thiếu từ bản sao khác, áp dụng rồi mới trả kết quả. Nếu không lấy được, proxy báo lỗi chứ không trả dữ liệu cũ.

| Kịch bản | Chứng minh |
|---|---|
| 1 | Read-Your-Writes: ghi ở S1, đọc ở S2 đang cũ |
| 2 | Monotonic Reads: đọc ở S1 rồi chuyển sang S3 |
| 3 | Độ trễ mạng và hội tụ của ba bản sao |
| 4 | Thiếu lịch sử thì chặn đọc, có lại thì phục hồi |

## Cài đặt và chạy

Cần Python 3.10 trở lên. Không cần cài thêm thư viện. Chạy từ thư mục gốc của repo; trên Windows thay `python3` bằng `python`.

```bash
cd chuong-07-session-proxy
python3 run_demo.py
python3 -m unittest -v
```

## Ảnh chụp màn hình

**Trace phục hồi bản sao cũ**

![Trace phục hồi bản sao cũ](images/terminal.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `session_proxy.py` | Vector, bản sao, mạng mô phỏng và proxy |
| `run_demo.py` | 4 kịch bản có kiểm tra kết quả |
| `test_session_proxy.py` | Kiểm thử tự động |
| `DESIGN_REPORT.md` | Báo cáo thiết kế |
| `execution_trace.log` | Kết quả chạy |
