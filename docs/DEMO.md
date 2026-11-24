# Chạy demo có chức năng

Trong File Explorer, nhấp đúp `start_demo.cmd` ở thư mục gốc. Đợi cửa sổ hiện `Patient Risk demo ready`, rồi mở **http://127.0.0.1:8765**. Giữ cửa sổ đang chạy; nhấn Ctrl+C để dừng. Bấm liên kết `.cmd` trong Codex sẽ mở mã nguồn, không thực thi tệp.

Có thể dùng PowerShell:

```powershell
.\scripts\start_app.ps1
```

Nếu cổng đang bận, dùng `.\scripts\start_app.ps1 -Port 8766` và mở địa chỉ với cổng mới. Không cần huấn luyện lại; ứng dụng nạp các mô hình có checksum đã lưu trong workspace.

## Các thao tác có thể thử

| Chức năng | Nhập / thao tác | Kết quả mới được tính |
| --- | --- | --- |
| Dự báo số ngày nằm viện | Sửa tuổi, loại nhập viện, tiền sử; bấm Dự báo | Số ngày từ model đã học, tải CSV kết quả |
| Dự báo tái nhập viện | Bổ sung chẩn đoán, xét nghiệm, thuốc, thông tin xuất viện | Nhãn ba lớp và điểm từng lớp |
| Xếp nhóm hồ sơ | Nhập hồ sơ lúc nhập viện | Cụm gần nhất, khoảng cách tới từng medoid và hồ sơ đại diện |
| Dự báo từ CSV | Tải CSV mẫu, sửa các dòng rồi chọn tệp | Chạy mô hình cho tối đa 1.000 hồ sơ, tải CSV dự báo |
| Tra luật chẩn đoán | Thử mã 411 hoặc các mã của bạn | Luật có vế trái phù hợp, số lượt hỗ trợ, support, confidence, lift |

Nút **Nạp hồ sơ mẫu** luân phiên ba hồ sơ giả. Khi dùng LOS mở rộng, hai hồ sơ mẫu đầu trả khoảng 3,00 và 4,05 ngày ở phiên bản hiện tại. Khi chọn baseline trung vị, mọi hồ sơ đều trả 4 ngày; đó là hành vi đúng của baseline.

Ở màn hình tái nhập viện, các thuốc ngoài insulin/metformin nằm trong phần mở rộng và mặc định theo mẫu giả là không dùng. Có thể chỉnh từng thuốc trước khi chạy. Các giá trị mẫu không phải hồ sơ người bệnh thật.

## Các ranh giới cần hiểu khi demo

- LOS chỉ nhận tám biến nhập viện. Chẩn đoán và thông tin cuối đợt không vào mô hình LOS.
- Mô hình LOS mở rộng mới được chọn trên development; chưa có kiểm chứng test độc lập.
- Điểm tái nhập viện là đầu ra chưa hiệu chỉnh, không phải xác suất lâm sàng đã xác nhận.
- Tỷ lệ tái nhập viện của cụm là thống kê nhóm lịch sử, không phải rủi ro cá nhân của hồ sơ đang nhập.
- Luật chẩn đoán mô tả đồng xuất hiện, không đề nghị chẩn đoán hoặc chứng minh nhân quả.

Ứng dụng chỉ phục vụ tại máy. Dữ liệu gửi từ biểu mẫu/tệp được xử lý trong bộ nhớ, không được lưu thành hồ sơ và không gửi sang dịch vụ bên ngoài. Các tệp CSV kết quả chỉ được tạo khi người dùng tải xuống từ trình duyệt.

## Kiểm thử không dùng trình duyệt

Sau khi đã bật máy chủ:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/smoke_demo.py
```

Script gửi yêu cầu thật qua HTTP để kiểm tra dự báo thay đổi theo hồ sơ, phân lớp, cụm gần nhất, luật, hai loại CSV, báo lỗi và chặn truy cập thư mục dữ liệu. Nó không sử dụng Computer Use.
