# Bộ bàn giao thực nghiệm fd45891cfdd2

- `REPORT.md`: kết quả thực nghiệm gốc, giữ nguyên lựa chọn mô hình.
- `DISCUSSION.md`: CRISP-DM, diễn giải, phân tích lỗi và bố cục thuyết trình.
- `figures/`: 6 biểu đồ gốc và 2 biểu đồ bổ sung. Nếu có mở rộng LOS, biểu đồ riêng nằm ở `los_extension/`.
- `classification/`, `regression/`, `clustering/`, `association/`: bảng tổng hợp và cấu hình đã chốt.
- `oof_pooled_metrics.csv`: chỉ số OOF gộp từ đúng checkpoint validation.
- `cohort_audit.csv` và `missingness_by_cohort.csv` ghi số lượt, số người, nhãn và tỷ lệ thiếu trước và sau lọc.
- `development_comparisons.csv` và `development_comparison_folds.csv` đối chiếu trọng số cây và cách biểu diễn tiền sử trên các fold phát triển.
- `classification_subgroups.csv`, `regression_subgroups.csv`: lỗi theo nhóm của mô hình đã cố định.
- `permutation_importance.csv`, `permutation_metadata.json`: giải thích trên development validation.
- `notebook_execution.json`: trạng thái chạy của 7 notebook ở thư mục `notebooks/` của dự án.
- `los_extension/`, `demo/` (nếu có): thực nghiệm chỉ trên development và dự báo từ ba đầu vào giả.
- `cluster_sensitivity/` (nếu có): độ nhạy theo nhóm biến và khoảng tin cậy của các cụm gốc.
- `index.html`: báo cáo ngoại tuyến, có bộ lọc bảng và ảnh nhúng, không cần dịch vụ web.
- `delivery_manifest.json`: checksum các tệp bàn giao và dấu vết nguồn phân tích bổ sung.

Bản tóm tắt không chứa dữ liệu gốc, dự báo từng lượt hoặc mô hình joblib. Các notebook đọc bảng tổng hợp và ảnh có sẵn; mở bằng kernel thuộc .venv đã cài các thư viện trong README. Khi chạy lại bước kiểm tra dữ liệu gốc, notebook tự bỏ qua nếu gói không có CSV nguồn.

Chạy lại thực nghiệm bằng `scripts/run.ps1`; dựng lại bộ bàn giao bằng `python scripts/build_delivery.py --run-id fd45891cfdd2 --execute-notebooks` sau khi thực nghiệm hoàn tất. Với một run mới, dùng ID trong `reports/LATEST.txt`. Lần test này đã được xem; không sử dụng để chọn lại cấu hình rồi gọi là kiểm chứng độc lập mới.
