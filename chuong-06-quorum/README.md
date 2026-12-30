# Bài tập Chương 6: Quorum-Based Key-Value Store (Voting Rules)

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 6)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go
- **Yêu cầu:** Implement and validate Gifford's quorum inequalities (NR + NW > N and NW > N/2) across simulated read/write configs.
- **Sản phẩm:** Quorum validator script, read-heavy vs. balanced test cases, console trace.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| Gifford Quorum Inequality Validation | 45% | `QuorumConfig`; test đối chiếu vét cạn với N từ 1 đến 6 |
| Read/Write Configuration Tests | 35% | Mục 2, 3, 5 trong demo |
| Documentation & Trace Output | 20% | README này và `execution_trace.log` |

## Hai luật bỏ phiếu

| Luật | Ngăn chặn | Lý do |
|---|---|---|
| `NR + NW > N` | Đọc dữ liệu cũ | Mọi quorum đọc giao với mọi quorum ghi, nên luôn thấy phiên bản mới nhất |
| `NW > N/2` | Hai lần ghi xung đột | Hai quorum ghi bất kỳ giao nhau, nên số phiên bản luôn tăng |

## Kiến trúc

```mermaid
flowchart LR
    C["Client"] --> Q["QuorumStore<br/>kiểm tra cấu hình, chọn quorum"]
    Q -->|"ghi: NW bản sao đầu"| R["R1 ... R5<br/>key -> (version, value)"]
    Q -->|"đọc: NR bản sao cuối"| R
```

- **Ghi:** lấy version lớn nhất trong quorum ghi, cộng 1, rồi ghi vào đủ NW bản sao. Không đủ bản sao thì từ chối trước khi thay đổi dữ liệu.
- **Đọc:** hỏi NR bản sao, trả về giá trị có version lớn nhất.
- Ghi chọn từ đầu, đọc chọn từ cuối: đây là trường hợp bất lợi nhất, nên kết quả đúng là nhờ hai luật chứ không nhờ may mắn.

## Đánh đổi (N = 5)

| Cấu hình | NR | NW | Chịu lỗi khi đọc | Chịu lỗi khi ghi | Phù hợp |
|---|---:|---:|---:|---:|---|
| Read-heavy | 1 | 5 | 4 | 0 | Đọc nhiều, hiếm khi ghi |
| Nghiêng về đọc | 2 | 4 | 3 | 1 | Đọc nhiều, cần ghi khi một node lỗi |
| Cân bằng | 3 | 3 | 2 | 2 | Ghi nhiều hoặc cần chịu lỗi đều |

Với tải ghi nhiều, `NR=5, NW=1` trông có vẻ tối ưu nhưng vi phạm luật `NW > N/2`. Vì NW nhỏ nhất hợp lệ là 3, cấu hình cân bằng cũng là cấu hình ghi rẻ nhất khi N = 5.

Mục 4 của demo cố ý tắt kiểm tra để cho thấy hậu quả: đọc mất dữ liệu vừa ghi, và hai giá trị khác nhau cùng mang version 1.

**Giới hạn:** mô phỏng đơn luồng trong bộ nhớ, chưa xử lý các lần ghi đồng thời, lỗi giữa chừng khi đang ghi hoặc phân vùng mạng.

## Cài đặt và chạy

Cần Python 3.10 trở lên. Không cần cài thêm thư viện. Chạy từ thư mục gốc của repo; trên Windows thay `python3` bằng `python`.

```bash
cd chuong-06-quorum
python3 run_demo.py
python3 -m unittest -v
```

## Ảnh chụp màn hình

**Kịch bản cân bằng, hậu quả khi vi phạm luật và chi phí theo tải**

![Kịch bản cân bằng, hậu quả khi vi phạm luật và chi phí theo tải](images/terminal.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `quorum_kv.py` | Kiểm tra quorum và key-value store |
| `run_demo.py` | 5 kịch bản có kiểm tra kết quả |
| `test_quorum_kv.py` | Kiểm thử tự động |
| `execution_trace.log` | Kết quả chạy |
