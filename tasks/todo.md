# Công việc nghiệm thu

- [x] Đã chạy bộ kiểm thử với Python 3.13.5 và riêng `requirements-lock.txt`. Có 120 kiểm thử đạt và 3 mục kiểm thử tùy chọn được bỏ qua do môi trường tối thiểu thiếu CatBoost hoặc Jupyter.
- [x] Đã dựng lại thực nghiệm UCI `fd45891cfdd2` từ dữ liệu gốc. Kiểm thử xác nhận thay đổi thời điểm tạo hoặc commit vẫn cho phép đối chiếu cùng thực nghiệm. Thay đổi dữ liệu, cấu hình, mã huấn luyện hoặc thư viện bị phát hiện.
- [x] Đã kiểm tra liên kết, SHA-256 và thực thi 8 notebook (38 ô mã) từ ZIP giải nén, bao gồm bảng pretrained của notebook 08.
- [x] Đã so sánh Decision Tree có và không có trọng số trên cùng năm fold.
- [x] Đã so sánh ba biến tiền sử với `prior_utilization` cho Decision Tree và Ridge. [25 kết quả theo fold](../reports/delivery/fd45891cfdd2/development_comparison_folds.csv)
- [x] Đã đối chiếu 12 dòng tập và điều kiện lọc, 600 dòng tỷ lệ thiếu theo biến. [Bảng luồng dữ liệu](../reports/delivery/fd45891cfdd2/cohort_audit.csv)
- [x] Đã chạy đạt 124 kiểm thử trong môi trường đầy đủ. Hai lệnh `scripts/run.ps1 -SkipDelivery` và `scripts/verify_delivery.py --run-id fd45891cfdd2 --portable` đã được kiểm tra. [Kết quả thực nghiệm](../reports/RESULTS.md)
