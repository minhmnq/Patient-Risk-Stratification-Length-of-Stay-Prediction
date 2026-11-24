# Chạy demo có chức năng

Mở **[Patient Risk — web dùng chung](https://patient-risk-minhmnq.densecoati32.chatgpt.site)**. Đợi biểu mẫu xuất hiện, sửa hồ sơ mẫu rồi bấm nút dự báo. Bạn bè dùng cùng link này, không cần cài Python hoặc chạy `start_demo.cmd`.

Các mô hình đã học chạy trong trình duyệt, không cần máy của người chia sẻ bật. Lần đầu dùng tái nhập viện, trình duyệt tải thêm khoảng 1 MiB; lần đầu bấm dự báo có thể cần chờ tải mô hình. Web Worker tính dự báo để giao diện vẫn phản hồi khi xử lý CSV.

## Các thao tác có thể thử

| Chức năng | Nhập / thao tác | Kết quả mới được tính |
| --- | --- | --- |
| Dự báo số ngày nằm viện | Sửa tuổi, loại nhập viện, tiền sử; bấm Dự báo | Số ngày từ model đã học, tải CSV kết quả |
| Dự báo tái nhập viện | Bổ sung chẩn đoán, xét nghiệm, thuốc, thông tin xuất viện | Nhãn ba lớp và điểm từng lớp |
| Xếp nhóm hồ sơ | Nhập hồ sơ lúc nhập viện | Cụm gần nhất, khoảng cách tới từng medoid và hồ sơ đại diện |
| Dự báo từ CSV | Tải CSV mẫu, sửa các dòng rồi chọn tệp | Chạy mô hình cho tối đa 1.000 hồ sơ, tải CSV dự báo |
| Tra luật chẩn đoán | Thử mã 411 hoặc các mã của bạn | Luật có vế trái phù hợp, số lượt hỗ trợ, support, confidence, lift |

Nút **Nạp hồ sơ mẫu** luân phiên ba hồ sơ giả. Bản web CatBoost hiện tại trả khoảng 3,35 và 4,02 ngày cho hai hồ sơ mẫu đầu. Khi chọn baseline trung vị, mọi hồ sơ đều trả 4 ngày; đó là hành vi đúng của baseline. Bản HGB ban đầu được giữ để tái lập và trả khoảng 3,00 / 4,05 ngày cho hai mẫu này.

Ở màn hình tái nhập viện, các thuốc ngoài insulin/metformin nằm trong phần mở rộng và mặc định theo mẫu giả là không dùng. Có thể chỉnh từng thuốc trước khi chạy. Các giá trị mẫu không phải hồ sơ người bệnh thật.

## Các ranh giới cần hiểu khi demo

- LOS chỉ nhận tám biến nhập viện. Chẩn đoán và thông tin cuối đợt không vào mô hình LOS.
- Mô hình LOS mở rộng mới được chọn trên development; chưa có kiểm chứng test độc lập.
- Điểm tái nhập viện là đầu ra chưa hiệu chỉnh, không phải xác suất lâm sàng đã xác nhận.
- Tỷ lệ tái nhập viện của cụm là thống kê nhóm lịch sử, không phải rủi ro cá nhân của hồ sơ đang nhập.
- Luật chẩn đoán mô tả đồng xuất hiện, không đề nghị chẩn đoán hoặc chứng minh nhân quả.

Dữ liệu từ biểu mẫu/CSV được xử lý trong bộ nhớ trình duyệt, không được gửi lên máy chủ hoặc lưu thành hồ sơ. Kết quả CSV chỉ được tạo khi người dùng tải xuống. Bản web không có tài khoản, kho bệnh án hay chia sẻ kết quả tự động giữa các người dùng.

## Chạy bản Python tại máy

Phần này dành cho nhóm phát triển, cần môi trường và mô hình đã tạo từ pipeline. Trong PowerShell ở thư mục dự án:

```powershell
.\scripts\start_app.ps1
```

Đợi hiện `Patient Risk demo ready`, rồi mở **http://127.0.0.1:8765**. Giữ tiến trình chạy trong lúc dùng bản cục bộ; nhấn Ctrl+C để dừng. Có thể nhấp đúp `start_demo.cmd` trong File Explorer; bấm liên kết `.cmd` trong Codex chỉ mở mã nguồn.

Nếu cổng đang bận, dùng `.\scripts\start_app.ps1 -Port 8766`. Bản Python xử lý yêu cầu trong bộ nhớ máy chạy server và không lưu thành hồ sơ. Xem [triển khai web](DEPLOYMENT.md) để phân biệt cách chạy này với bản hosting.

Để chạy bản Python với đúng mô hình nâng cấp đã refit (cần môi trường pretrained và artifact):

```powershell
.\.venv-pretrained\Scripts\python.exe -X utf8 -u -m patient_risk.serving.app --port 8767 --experiment 452996191a04
```

## Kiểm thử không dùng trình duyệt

Sau khi đã bật máy chủ:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/smoke_demo.py
```

Script gửi yêu cầu thật qua HTTP để kiểm tra dự báo thay đổi theo hồ sơ, phân lớp, cụm gần nhất, luật, hai loại CSV, báo lỗi và chặn truy cập thư mục dữ liệu. Nó không sử dụng Computer Use.
