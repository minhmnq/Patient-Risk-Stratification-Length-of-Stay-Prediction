# Công việc nghiệm thu

- [x] Đã chạy bộ kiểm thử với Python 3.13.5 và riêng `requirements-lock.txt`. Có 120 kiểm thử đạt và 3 mục kiểm thử tùy chọn được bỏ qua do môi trường tối thiểu thiếu CatBoost hoặc Jupyter.
- [x] Đã dựng lại thực nghiệm UCI `fd45891cfdd2` từ dữ liệu gốc. Kiểm thử xác nhận thay đổi thời điểm tạo hoặc commit vẫn cho phép đối chiếu cùng thực nghiệm. Thay đổi dữ liệu, cấu hình, mã huấn luyện hoặc thư viện bị phát hiện.
- [x] Đã kiểm tra liên kết, SHA-256 và thực thi 8 notebook (38 ô mã) từ ZIP giải nén, bao gồm bảng pretrained của notebook 08.
- [x] Đã so sánh Decision Tree có và không có trọng số trên cùng năm fold.
- [x] Đã so sánh ba biến tiền sử với `prior_utilization` cho Decision Tree và Ridge. [25 kết quả theo fold](../reports/delivery/fd45891cfdd2/development_comparison_folds.csv)
- [x] Đã đối chiếu 12 dòng tập và điều kiện lọc, 600 dòng tỷ lệ thiếu theo biến. [Bảng luồng dữ liệu](../reports/delivery/fd45891cfdd2/cohort_audit.csv)
- [x] Đã chạy đạt 124 kiểm thử trong môi trường đầy đủ. Hai lệnh `scripts/run.ps1 -SkipDelivery` và `scripts/verify_delivery.py --run-id fd45891cfdd2 --portable` đã được kiểm tra. [Kết quả thực nghiệm](../reports/RESULTS.md)
- [x] Đã hoàn thiện mở rộng Đa GPU tối ưu theo kiến trúc (`gpu_profiles.py`, đo kiểm RTX 5080 **10,68×** tăng tốc / **-95,9%** đỉnh VRAM), `tabicl_topics_e8` (Skrub GapEncoder), Kiểm toán Công bằng 4 phân nhóm, Decision Curve Analysis và gói hiệu chỉnh phục vụ. [Tối ưu Đa GPU](../docs/GPU_OPTIMIZATION.md)
- [x] Đã nâng cấp Web Demo cục bộ (Platt `<30`, Triage Tier, Risk Threshold Slider, Conformal 80% LOS, Local Risk Factors) và kiểm chứng trực tiếp qua `scripts/smoke_demo.py`.
- [x] Đã tạo và thực thi `notebooks/09_gpu_calibration_conformal_shap.ipynb` (10 ô mã, 6 biểu đồ nhúng, 0 lỗi), sinh [Báo cáo tổng hợp HTML/PDF](../reports/FINAL_REPORT.html) và [Slide bảo vệ 12 trang](../reports/DEFENSE_SLIDES.html).
- [x] Đã thêm GitHub Actions CI Python + Node.js ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)), đồng bộ `1e-10` giữa Python serving và JS Web Worker (`347/347` request), bổ sung Mondrian Conformal LOS theo tầng dự báo và xác nhận **143 kiểm thử đạt** cùng `verify_delivery.py --run-id fd45891cfdd2` PASS.
