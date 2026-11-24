# Ví dụ dự báo theo lô

Ba dòng trong `admission.csv` và `discharge.csv` là dữ liệu giả được viết để minh họa định dạng, không phải lượt bệnh nhân thật hoặc tập đánh giá. Không có nhãn đúng để đo chất lượng dự báo từ ba ví dụ này. Tạo lại bằng `python scripts/create_demo_inputs.py`.

- `admission.csv`: tám biến biết khi nhập viện, dùng cho LOS.
- `discharge.csv`: thêm chẩn đoán và thông tin cuối đợt, dùng cho tái nhập viện.
- `encounter_id` là nhãn đối chiếu tùy chọn, giữ nguyên trong kết quả và không vào mô hình.

Đọc `docs/PREDICTION.md` để chạy lệnh dự báo và xem ý nghĩa điểm số. Các mô hình nhị phân đã học phải có tại máy; ZIP tổng hợp không kèm chúng.
