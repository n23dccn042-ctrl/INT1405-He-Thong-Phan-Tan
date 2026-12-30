# Báo cáo thiết kế: Mô phỏng hệ thống tệp phân tán

## Mục tiêu

Mô phỏng ba ý chính của NFS và HDFS: file handle, cache close-to-open có TTL, và chunk được nhân bản 2 lần. Chỉ dùng thư viện chuẩn của Python.

## Thành phần

- **Metadata server:** một tiến trình TCP. Mỗi RPC là một dòng JSON có giới hạn kích thước. Các thao tác metadata được tuần tự hoá bằng khoá.
- **Client:** ba tiến trình độc lập, mỗi client có cache riêng.
- **DataNode:** ba thư mục trên đĩa do server quản lý.

RPC gồm LOOKUP, GETATTR, READ, WRITE, STATUS và FAIL_NODE. OPEN và CLOSE là thao tác phía client, dùng các RPC trên.

## File handle

LOOKUP chuẩn hoá đường dẫn tuyệt đối rồi trả về một chuỗi ngẫu nhiên. Handle không để lộ đường dẫn hay vị trí lưu trữ, và giữ nguyên trong suốt thời gian server chạy.

## Cache và tính nhất quán

| Thao tác | Hành vi |
|---|---|
| OPEN | Luôn hỏi `mtime` của server, dù TTL còn hạn |
| READ | Dùng cache khi TTL còn hạn; hết hạn thì so `mtime`, khác thì tải lại |
| WRITE | Chỉ ghi vào cache |
| CLOSE | Gửi nội dung đã sửa lên server, `mtime` tăng |

Một client đang mở file có thể đọc dữ liệu cũ tối đa một khoảng TTL. Đây là đánh đổi của close-to-open: ít RPC hơn nhưng nhất quán yếu hơn.

WRITE gửi kèm `mtime` mà client đã biết. Nếu server đã có bản mới hơn, lần CLOSE bị từ chối và dữ liệu chưa lưu được giữ lại ở client, tránh ghi đè âm thầm.

## Chunk và phục hồi

Nội dung được cắt thành chunk 8 byte trong demo; kích thước nhỏ giúp thấy nhiều chunk với một file ngắn. Mỗi chunk có hai bản trên hai DataNode khác nhau và một mã SHA-256. Metadata chỉ được thay sau khi mọi chunk mới đã ghi xong.

Khi một DataNode lỗi, server tìm bản còn lại có checksum đúng và chép sang node khoẻ khác. Nếu không đủ node hoặc không còn bản nào đúng, server báo thiếu bản sao hoặc mất dữ liệu, không báo phục hồi thành công.

## Kiểm chứng

`test_dfs.py` kiểm tra handle, nội dung chunk, checksum, phục hồi, xung đột ghi, RPC sai định dạng, TTL và toàn bộ demo ba client. Để không phải chờ, demo dùng TTL 30 giây và tua đồng hồ của client thêm 31 giây; `mtime` của server là thời gian thật.

## Giới hạn

- Không phải NFS hay Hadoop thật, không gắn được vào hệ điều hành.
- Lỗi DataNode được kích hoạt bằng FAIL_NODE, không phát hiện qua heartbeat.
- Dữ liệu đi qua metadata server, trong khi HDFS thật cho client nối thẳng tới DataNode.
- Metadata chỉ ở bộ nhớ, mất khi server dừng. Không có xác thực, chỉ dùng trên localhost.
