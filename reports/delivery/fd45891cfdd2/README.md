# Bộ bàn giao thực nghiệm fd45891cfdd2

- `REPORT.md`: kết quả thực nghiệm gốc, giữ nguyên lựa chọn mô hình.
- `DISCUSSION.md`: CRISP-DM, diễn giải, phân tích lỗi và bố cục thuyết trình.
- `figures/`: 6 biểu đồ gốc và 2 biểu đồ bổ sung. Nếu có mở rộng LOS, biểu đồ riêng nằm ở `los_extension/`.
- `classification/`, `regression/`, `clustering/`, `association/`: bảng tổng hợp và cấu hình đã chốt.
- `oof_pooled_metrics.csv`: chỉ số OOF gộp từ đúng checkpoint validation.
- `classification_subgroups.csv`, `regression_subgroups.csv`: lỗi theo nhóm của mô hình đã cố định.
- `permutation_importance.csv`, `permutation_metadata.json`: giải thích trên development validation.
- `notebook_execution.json`: trạng thái chạy của 6 notebook ở thư mục `notebooks/` của dự án.
- `los_extension/`, `demo/` (nếu có): thực nghiệm chỉ trên development và dự báo từ ba đầu vào giả.
- `delivery_manifest.json`: checksum các tệp bàn giao và dấu vết nguồn phân tích bổ sung.

Bản tóm tắt không chứa dữ liệu gốc, dự báo từng lượt hoặc mô hình joblib. Các notebook đọc bảng tổng hợp và ảnh có sẵn; mở bằng kernel thuộc .venv đã cài các thư viện trong README. Khi chạy lại bước kiểm tra dữ liệu gốc, notebook tự bỏ qua nếu gói không có CSV nguồn.

Chạy lại thực nghiệm bằng `scripts/run.ps1`; dựng lại bộ bàn giao bằng `python scripts/build_delivery.py --run-id fd45891cfdd2 --execute-notebooks` sau khi thực nghiệm hoàn tất. Với một run mới, dùng ID trong `reports/LATEST.txt`. Lần test này đã được xem; không sử dụng để chọn lại cấu hình rồi gọi là kiểm chứng độc lập mới.
