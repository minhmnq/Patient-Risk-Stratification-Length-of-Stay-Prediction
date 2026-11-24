# Pilot pretrained

Không tính lại chỉ số test. Dùng đúng fold bệnh nhân và biến theo thời điểm của run gốc.
Ngữ cảnh pretrained được lấy mẫu theo bệnh nhân, không dùng nhãn để chọn mẫu. Số lượt ngữ cảnh được ghi ở từng dòng; đây là cấu hình giới hạn tài nguyên, không phải pretrained dùng toàn bộ dữ liệu học.

## Kết quả hiện có

| task | model | folds_complete | validation_rows | selection_eligible | seconds | mae_mean | mae_std | rmse_mean | rmse_std | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| los | current_hgb | 1 | 256 | False | 0.0000 | 2.3701 | — | 3.2630 | — | — | — | — | — |
| los | dummy | 1 | 256 | False | 0.0000 | 2.4375 | — | 3.2644 | — | — | — | — | — |
| los | tabicl_ctx1024 | 1 | 256 | False | 12.7050 | 2.4279 | — | 3.2775 | — | — | — | — | — |
| los | tabicl_ctx256 | 1 | 256 | False | 19.0935 | 2.3896 | — | 3.2134 | — | — | — | — | — |
| los | tabpfn_v2_ctx512 | 1 | 256 | False | 16.7319 | 2.4305 | — | 3.2601 | — | — | — | — | — |
| readmission | current_rf | 1 | 256 | False | 0.0000 | — | — | — | — | 0.4116 | — | 0.2100 | — |
| readmission | dummy | 1 | 256 | False | 0.0000 | — | — | — | — | 0.2389 | — | 0.0898 | — |
| readmission | tabicl_ctx1024 | 1 | 256 | False | 12.9114 | — | — | — | — | 0.3472 | — | 0.1411 | — |
| readmission | tabicl_ctx256 | 1 | 256 | False | 4.7218 | — | — | — | — | 0.3428 | — | 0.1099 | — |
| readmission | tabpfn_v2_ctx512 | 1 | 256 | False | 37.1969 | — | — | — | — | 0.2422 | — | 0.0908 | — |

## Phạm vi và diễn giải

Validation limit: `256` mỗi fold. Folds được yêu cầu: `[0]`.
Pilot và lượt chưa đủ năm fold không được chọn để thay mô hình đang phục vụ.
LOS dùng trung vị dự báo của TabICL/TabPFN hoặc objective MAE của CatBoost. LOS chỉ có tám biến nhập viện.
Tái nhập viện báo cáo Macro-F1 và Average Precision lớp `<30`; điểm mô hình chưa phải xác suất lâm sàng đã hiệu chỉnh.
Baseline và mô hình hiện tại được đối chiếu trên chính những dòng validation đó, dùng dự báo đã lưu của run gốc.
Các checkpoint và dữ liệu ngữ cảnh nằm ngoài Git; báo cáo chỉ chứa số liệu tổng hợp.
