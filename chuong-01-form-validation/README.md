# Bài tập Chương 1: Client-Server Form-Validation Split Layout

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 1)

- **Ngôn ngữ / công nghệ:** Architecture / Web (JS + HTTP)
- **Yêu cầu:** Design a client-server split architecture offloading input validation to the client to hide WAN latency.
- **Sản phẩm:** Architecture diagram, latency-hiding rationale, client/server interface split.

Yêu cầu chi tiết trong slide bài giảng:

- Task 1: Xây dựng form đăng ký kiểm tra phía server; quan sát độ trễ khứ hồi khi gửi dữ liệu sai.
- Task 2: Đưa mã JavaScript xuống client để kiểm tra định dạng trước khi gửi.
- Task 3: Đo chênh lệch hiệu năng; chỉ ra giả định sai nào của Peter Deutsch được giảm nhẹ.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| Architecture & Latency-Hiding Rationale | 40% | Sơ đồ, công thức và bảng đo bên dưới |
| Client-Server Split & Interface Design | 35% | Bảng phân chia trách nhiệm và API |
| Edge-Case & Security Considerations | 25% | Server kiểm tra lại; `measure_latency.py` gửi thẳng dữ liệu bị sửa |

## Kiến trúc

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt (JavaScript)
    participant S as Server (Python)
    U->>C: Nhập dữ liệu, bấm gửi
    C->>C: Kiểm tra định dạng
    alt Sai định dạng
        C-->>U: Báo lỗi ngay, 0 request
    else Đúng định dạng
        C->>S: POST /api/register
        Note over C,S: Độ trễ WAN mô phỏng
        S->>S: Kiểm tra lại (quyết định cuối)
        S-->>C: 201 hoặc 422
        C-->>U: Hiển thị kết quả
    end
```

| Client | Server |
|---|---|
| Phản hồi nhanh về định dạng tên, email, mật khẩu | Kiểm tra lại toàn bộ, là bên quyết định |
| Người dùng có thể sửa hoặc bỏ qua, nên không đáng tin | Chặn sai kiểu dữ liệu, JSON hỏng, body quá lớn |

**API:** `POST /api/register`, body JSON `{"name", "email", "password"}`. Kết quả: `201` hợp lệ, `422` lỗi theo từng trường, `400` JSON hỏng, `413` body quá lớn.

## Vì sao che được độ trễ

Với `n` lần nhập sai và thời gian khứ hồi `RTT`, thời gian chờ tránh được xấp xỉ `n × RTT`. Kết quả chạy thật (3 lần sai, 1 lần đúng, trễ 1200 ms; số liệu thay đổi nhẹ giữa các lần chạy):

| Cách kiểm tra | Số request | Tổng thời gian chờ |
|---|---:|---:|
| Server-only | 4 | 4821 ms |
| Local + server | 1 | 1204 ms |

Các giả định sai của Peter Deutsch được giảm nhẹ: *latency is zero*, *bandwidth is infinite*, *transport cost is zero*, và một phần *the network is reliable* (vẫn báo lỗi định dạng khi mất mạng). Cách này **không** giải quyết *the network is secure*, vì vậy server luôn phải kiểm tra lại.

`measure_latency.py` dùng hàm Python tương đương để thay cho luật JavaScript khi đo; giao diện web dùng mã JavaScript thật.

## Cài đặt và chạy

Cần Python 3.10 trở lên. Không cần cài thêm thư viện. Chạy từ thư mục gốc của repo; trên Windows thay `python3` bằng `python`.

```bash
cd chuong-01-form-validation
python3 server.py
```

Mở `http://localhost:3000`, nhập tên `A`, email `wrong`, mật khẩu `short` ở cả hai form rồi so sánh bảng đo. Đổi độ trễ bằng `WAN_DELAY_MS=2000 python3 server.py`.

Đo tự động và chạy test (không cần bật server trước):

```bash
python3 measure_latency.py
python3 -m unittest -v
```

## Ảnh chụp màn hình

**Dữ liệu sai: form A chờ server, form B báo lỗi ngay và không gửi request**

![Dữ liệu sai: form A chờ server, form B báo lỗi ngay và không gửi request](images/web-demo.png)

**Kết quả đo và thử dữ liệu bị sửa**

![Kết quả đo và thử dữ liệu bị sửa](images/terminal.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `server.py` | HTTP server, kiểm tra dữ liệu, mô phỏng độ trễ |
| `public/index.html` | Giao diện và luật kiểm tra JavaScript |
| `measure_latency.py` | Đo độ trễ và thử dữ liệu bị sửa |
| `test_server.py` | Kiểm thử tự động |
| `latency_trace.log` | Kết quả đo |
