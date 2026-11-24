# Triển khai web dùng chung

URL: **[Patient Risk](https://patient-risk-minhmnq.densecoati32.chatgpt.site)**. Đây là website công khai trên Sites, không phụ thuộc tiến trình Python hoặc tunnel trên máy phát triển. Cấu hình Site được lưu tại `deploy/shared/hosting.json`; giữ nguyên `project_id` khi cập nhật.

## Cách hoạt động

Hosting phục vụ HTML, CSS, JavaScript, báo cáo và mô hình đã xuất. Biểu mẫu gọi bộ xử lý Web Worker trong trình duyệt. Worker tải mô hình khi cần, kiểm tra SHA-256, giải nén gzip và thực hiện suy luận. Không có endpoint gửi bệnh án về server, không có cơ sở dữ liệu người dùng. Cần trình duyệt hiện đại có ES modules, Web Worker, Web Crypto và DecompressionStream (gzip).

| Chức năng | Mô hình hoặc dữ liệu được dùng |
| --- | --- |
| LOS ban đầu | DummyRegressor trung vị, cố định 4 ngày |
| LOS mở rộng | 150 cây của HistGradientBoostingRegressor đã học |
| Tái nhập viện | 200 cây RandomForestClassifier đã học, kèm imputer và one-hot encoder |
| Xếp nhóm | Gower log1p, medoid và profile development của run gốc |
| Tra luật | Các luật cố định đã kiểm chứng trên test trong run gốc |
| CSV | Cùng bộ tiền xử lý và suy luận, tối đa 1.000 dòng / 2 MiB |

Các model không được huấn luyện lại khi xuất web. Bộ xuất chỉ đọc mô hình Python sau khi kiểm tra checksum bằng `DemoService`. Bản nhị phân chỉ giữ cấu trúc cần suy luận và giá trị lá; không mang CSV bệnh nhân, ID bệnh nhân hoặc môi trường Python lên hosting. Hồ sơ đại diện phân cụm chỉ có tám biến nhập viện như bản demo Python.

Mã suy luận dùng JavaScript số thực 64 bit; đầu vào Random Forest được chuyển float32 như scikit-learn. HGB giữ float64. LOS vẫn được chặn 1–14 ngày. Điểm lớp, giới hạn kiểm chứng và diễn giải thống kê được giữ như bản Python.

## Dựng và kiểm tra

Cần môi trường Python cùng model của run `fd45891cfdd2`, LOS extension `489de08c27f3`, và Node.js. Những artifact lớn vẫn nằm ngoài Git; muốn dựng lại từ clone mới phải tạo chúng bằng pipeline trong README trước.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/build_shared_web.py
.\.venv\Scripts\python.exe -X utf8 scripts/check_shared_web.py
node --check .delivery-cache/patient-risk-site/public/app.js
```

Bộ đối chiếu gồm 329 yêu cầu: ba lô dự báo, gán cụm, luật và đầu vào không hợp lệ. Có 256 hồ sơ development cộng mẫu giả và đầu vào biên (nhóm tuổi, mức đếm lớn, thiếu chủng tộc, danh mục chưa gặp). Kiểm tra nhãn và số thực với dung sai tuyệt đối `1e-10`, gồm CSV kết quả. Không dùng các phép so sánh này để chọn mô hình hoặc tính thêm chỉ số test.

`scripts/build_shared_web.py` tạo source triển khai tại `.delivery-cache/patient-risk-site/`. `public/` chứa tệp xuất và `build.mjs` sao chép chúng vào `dist/`. Source và artifact triển khai được đồng bộ với repository riêng của Site qua workflow của plugin Sites; credential ngắn hạn chỉ truyền qua stdin, không lưu trong repo. Dùng Site hiện có trong manifest để lấy credential, đồng bộ source, đóng gói archive, lưu version rồi deploy công khai. Không tạo Site mới cho mỗi lần cập nhật.

Sau khi deploy, kiểm tra tệp thật và Web Worker qua HTTP, không dùng Computer Use:

```powershell
node scripts/smoke_shared_web.mjs https://patient-risk-minhmnq.densecoati32.chatgpt.site
```

Phép thử tải đúng `worker.mjs` và `engine.mjs` của bản công khai, chạy bằng Node worker_threads với các API Web Worker tương ứng; kiểm tra tải/giải nén/checksum mô hình, đủ năm chức năng, lô 1.000 hồ sơ, CSV và báo lỗi. Đây không phải kiểm tra bố cục hoặc thao tác bằng trình duyệt. Có thể dùng ảnh người dùng chụp để rà soát giao diện.
