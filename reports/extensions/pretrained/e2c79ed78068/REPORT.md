# Pilot pretrained

Không tính lại chỉ số test. Dùng đúng fold bệnh nhân và biến theo thời điểm của run gốc.
Ngữ cảnh pretrained được lấy mẫu theo bệnh nhân, không dùng nhãn để chọn mẫu. Số lượt ngữ cảnh được ghi ở từng dòng; đây là cấu hình giới hạn tài nguyên, không phải pretrained dùng toàn bộ dữ liệu học.

## Kết quả hiện có

| task | model | folds_complete | validation_rows | selection_eligible | seconds | mae_mean | mae_std | rmse_mean | rmse_std | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| los | current_hgb | 5 | 5120 | False | 0.0000 | 2.1478 | 0.1043 | 2.9815 | 0.1170 | — | — | — | — |
| los | dummy | 5 | 5120 | False | 0.0000 | 2.2262 | 0.0772 | 2.9641 | 0.0996 | — | — | — | — |
| los | tabicl_ctx4096_e2 | 5 | 5120 | False | 271.2286 | 2.1805 | 0.0880 | 2.9935 | 0.1025 | — | — | — | — |
| readmission | current_rf | 5 | 5120 | False | 0.0000 | — | — | — | — | 0.4214 | 0.0094 | 0.2292 | 0.0511 |
| readmission | dummy | 5 | 5120 | False | 0.0000 | — | — | — | — | 0.2284 | 0.0039 | 0.1154 | 0.0050 |
| readmission | tabicl_ctx4096_e2 | 5 | 5120 | False | 410.2325 | — | — | — | — | 0.4230 | 0.0148 | 0.2201 | 0.0460 |

## Phạm vi và diễn giải

Validation limit: `1024` mỗi fold. Folds được yêu cầu: `[0, 1, 2, 3, 4]`.
Pilot và lượt chưa đủ năm fold không được chọn để thay mô hình đang phục vụ.
LOS dùng trung vị dự báo của TabICL/TabPFN hoặc objective MAE của CatBoost. LOS chỉ có tám biến nhập viện.
Tái nhập viện báo cáo Macro-F1 và Average Precision lớp `<30`; điểm mô hình chưa phải xác suất lâm sàng đã hiệu chỉnh.
Baseline và mô hình hiện tại được đối chiếu trên chính những dòng validation đó, dùng dự báo đã lưu của run gốc.
Các checkpoint và dữ liệu ngữ cảnh nằm ngoài Git; báo cáo chỉ chứa số liệu tổng hợp.
