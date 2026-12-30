# Bài tập Chương 2: Communication & Naming Lab (RPC / DNS)

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 2)

- **Ngôn ngữ / công nghệ:** Python / C / Linux CLI (dig, BIND)
- **Yêu cầu:** Configure a basic RPC client-server stub or test DNS hierarchical zone and record resolution.
- **Sản phẩm:** RPC stub or DNS zone config, query trace output, short verification summary.

Yêu cầu chi tiết trong slide bài giảng:

- Task: Implement a mini-DHT registry and messaging client.
- Step 1: Use Sockets/MPI to establish node communication.
- Step 2: Build an O(log N) finger table for flat name resolution.
- Deliverable: A fault-tolerant system where a client can discover and message a node even if its IP address changes.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| RPC Stub / DNS Zone Configuration | 40% | Chọn nhánh RPC: `rpc_stub.py` |
| Resolution & Query Trace Verification | 40% | `rpc_trace.log`, `dht_trace.log` |
| Short Lab Summary | 20% | Mục tóm tắt bên dưới |

Danh sách bài tập yêu cầu RPC hoặc DNS, còn slide bài giảng yêu cầu mini-DHT. Bài nộp gồm cả hai: **Phần A - RPC stub** và **Phần B - mini-DHT**.

## Phần A: RPC stub

```mermaid
sequenceDiagram
    participant C as Client
    participant CS as Client stub
    participant SS as Server stub
    participant P as Thủ tục thật
    C->>CS: add(20, 22)
    CS->>CS: Kiểm tra kiểu, marshal
    CS->>SS: TCP: 4 byte độ dài + JSON
    SS->>SS: Unmarshal, kiểm tra lại
    SS->>P: add(20, 22)
    P-->>SS: 42
    SS-->>CS: Marshal kết quả
    CS-->>C: 42
```

Hai stub dùng chung một bảng `INTERFACE`, nên thống nhất về tên thủ tục, số lượng và kiểu tham số.

## Phần B: mini-DHT

- Mỗi node là một tiến trình TCP, ID = `SHA1(tên) mod 2^8` trên vòng Chord.
- Finger table trỏ tới successor của `id + 2^i`, nên số bước tìm kiếm là O(log N) khi N lớn.
- Bản ghi `tên -> địa chỉ` được lưu ở node chủ và hai node kế tiếp.
- Khi node đổi địa chỉ, nó đăng ký lại cùng tên; client vẫn tìm thấy.

## Tóm tắt kết quả

- RPC che giấu việc truyền thông: `stub.add(20, 22)` trông như lời gọi cục bộ, nhưng lỗi mạng vẫn lộ ra ngoài (mục 5 trong trace).
- Lỗi ở thủ tục từ xa được gửi về client và không làm server dừng.
- Tên phẳng tách định danh khỏi vị trí: `gamma` đổi cổng mà client không phải sửa gì.
- Khi `alpha` ngừng chạy, client dùng `beta` và tin nhắn vẫn được gửi.

**Giới hạn:** RPC không tự gửi lại khi lỗi, nên client không biết chắc thủ tục đã chạy hay chưa nếu mất kết nối giữa chừng. DHT chưa có ổn định vòng định kỳ và xác thực.

## Cài đặt và chạy

Cần Python 3.10 trở lên. Không cần cài thêm thư viện. Chạy từ thư mục gốc của repo; trên Windows thay `python3` bằng `python`.

```bash
cd chuong-02-rpc-dht
python3 run_rpc_demo.py
python3 run_dht_demo.py
python3 -m unittest -v
```

`run_dht_demo.py` tự bật và tắt các tiến trình node. Có thể mở `dht_simulator.html` bằng trình duyệt và bấm **Load demo** để xem vòng Chord. Kiểm tra logic của trình mô phỏng (cần Node.js, không bắt buộc): `node test_dht_logic.js`.

## Ảnh chụp màn hình

**Trình mô phỏng vòng Chord**

![Trình mô phỏng vòng Chord](images/dht-simulator.png)

**Trace RPC**

![Trace RPC](images/terminal-rpc.png)

**Trace DHT**

![Trace DHT](images/terminal-dht.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `rpc_stub.py` | Interface, client stub, server stub, định dạng truyền |
| `run_rpc_demo.py` | Demo RPC từ đầu đến cuối |
| `mini_dht.py`, `client.py` | Node DHT và client nhắn tin |
| `run_dht_demo.py` | Demo 3 tiến trình, đổi địa chỉ, node lỗi |
| `dht_simulator.html` | Mô phỏng trực quan |
| `test_rpc_dht.py`, `test_dht_logic.js` | Kiểm thử tự động |
| `rpc_trace.log`, `dht_trace.log` | Kết quả chạy |
