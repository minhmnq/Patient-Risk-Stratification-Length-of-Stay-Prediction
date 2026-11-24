# Cho bạn bè dùng thử

Ứng dụng được chia sẻ bằng một link HTTPS tạm của Cloudflare Quick Tunnel. Bạn bè mở link bằng trình duyệt, không cần cài Python hoặc tải mô hình. Các nút vẫn gọi mô hình Python đang chạy trên máy chủ của người chia sẻ.

## Điều kiện hoạt động

- Máy đang chạy demo và tiến trình cloudflared phải còn hoạt động, có kết nối Internet.
- Link thuộc phiên dùng thử, có thể thay đổi khi bật lại tunnel.
- Ai có link đều có thể truy cập. Dùng các hồ sơ giả hoặc nút nạp mẫu khi thử.
- Ứng dụng không lưu hồ sơ gửi lên; dữ liệu được truyền qua Cloudflare tới máy chạy demo để xử lý.

## Xem hoặc bật lại link

Link và PID của phiên đang chạy nằm trong `artifacts/public-sharing.json`. Trong PowerShell tại thư mục dự án:

```powershell
.\scripts\share_demo.ps1
```

Nếu phiên cũ còn hoạt động, script trả lại cùng URL. Nếu cần tạo phiên mới, hostname có thể thay đổi. Công cụ cloudflared chính thức đã được đặt tại `artifacts/tools/cloudflared.exe`; checksum được kiểm tra với bản phát hành 2026.11.2.

## Tắt chia sẻ

```powershell
.\scripts\stop_sharing.ps1
```

Script kiểm tra PID và đường dẫn executable trước khi dừng đúng tiến trình tunnel được ghi nhận. Ứng dụng cục bộ vẫn dùng được; link bên ngoài ngừng hoạt động.

## Kiểm tra lại từ link bên ngoài

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/smoke_demo.py --url https://TEN-LINK.trycloudflare.com
```

Phép thử gửi Origin đúng như trình duyệt để kiểm tra cả POST dự báo. Chỉ một origin HTTPS đã được cấu hình cụ thể được thêm vào danh sách cho phép. Không dùng wildcard CORS, không chia sẻ thư mục gốc, CSV bệnh nhân hoặc model nhị phân.

Nguồn: [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) và [bản phát hành cloudflared chính thức](https://github.com/cloudflare/cloudflared/releases/tag/2026.11.2).
