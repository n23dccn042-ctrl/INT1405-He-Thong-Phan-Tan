# Bài tập Chương 12: Distributed File System (NFS/HDFS) Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 12)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go (Sockets)
- **Yêu cầu:** Socket-based VFS/Metadata Server and 3 Clients implementing NFS file handles, Close-to-Open TTL, and HDFS 2x chunks.
- **Sản phẩm:** Server & client source code, RPC interaction console trace, design report.

Yêu cầu chi tiết trong slide bài giảng:

1. Implement File Handle generation and VFS lookup table.
2. Implement Close-to-Open consistency caching with `mtime` TTL validation.
3. Implement HDFS 2x Chunk Replication across simulated DataNode storage directories.
4. Log client/server RPC interaction traces to terminal console.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| NFS File Handle & RPC VFS Lookup Implementation | 30% | LOOKUP trong `dfs.py` |
| Close-to-Open Caching & TTL Attribute Validation | 30% | `RPCClient` trong `dfs.py` |
| HDFS Chunk Slicing & Replication Recovery | 25% | `MetadataStore` trong `dfs.py` |
| Code Quality, Documentation & Design Report | 15% | [DESIGN_REPORT.md](DESIGN_REPORT.md) |

## Kiến trúc

```mermaid
flowchart LR
    C1["Client 1<br/>cache + TTL"] & C2["Client 2<br/>cache + TTL"] & C3["Client 3<br/>cache + TTL"] -->|RPC qua TCP| M["Metadata Server<br/>path -> handle -> chunks"]
    M --> D1[("DataNode_1")]
    M --> D2[("DataNode_2")]
    M --> D3[("DataNode_3")]
```

Demo chạy một server và ba client ở các tiến trình riêng:

1. Ba client LOOKUP cùng đường dẫn và nhận cùng một file handle.
2. Client 2 ghi: dữ liệu nằm ở cache cho đến khi CLOSE.
3. Client 1 còn thấy dữ liệu cũ trong thời gian TTL; hết TTL thì so `mtime` và tải bản mới.
4. Client 3 mở lại file và thấy dữ liệu mới ngay (close-to-open).
5. DataNode_2 lỗi: các chunk được nhân bản lại từ DataNode_1 sang DataNode_3 để đủ 2 bản.

## Cài đặt và chạy

Cần Python 3.10 trở lên. Không cần cài thêm thư viện. Chạy từ thư mục gốc của repo; trên Windows thay `python3` bằng `python`.

```bash
cd chuong-12-dfs
python3 run_demo.py
python3 -m unittest -v
```

Demo tự chọn cổng trống, tự dọn tiến trình và dữ liệu tạm khi kết thúc.

## Ảnh chụp màn hình

**Trace RPC và phục hồi chunk**

![Trace RPC và phục hồi chunk](images/terminal.png)

**Phần cuối của trace: Client 3 mở lại file và nhận bản mới**

![Trace của Client 3](images/terminal-client3.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `dfs.py` | Metadata server, DataNode và client |
| `run_demo.py` | Demo 1 server và 3 client |
| `test_dfs.py` | Kiểm thử tự động |
| `DESIGN_REPORT.md` | Báo cáo thiết kế |
| `execution_trace.log` | Kết quả chạy |
