# So sánh mô hình trên đầy đủ development validation

Không tính lại chỉ số test. Dùng đúng fold bệnh nhân và biến theo thời điểm của run gốc.
Ngữ cảnh pretrained được lấy mẫu theo bệnh nhân, không dùng nhãn để chọn mẫu. Số lượt ngữ cảnh được ghi ở từng dòng; đây là cấu hình giới hạn tài nguyên, không phải pretrained dùng toàn bộ dữ liệu học.

## Kết quả hiện có

| task | model | folds_complete | validation_rows | selection_eligible | seconds | mae_mean | mae_std | rmse_mean | rmse_std | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| los | catboost_depth5 | 5 | 81613 | True | 78.2209 | 2.2009 | 0.0100 | 3.0200 | 0.0150 | — | — | — | — |
| los | catboost_depth7 | 5 | 81613 | True | 87.1157 | 2.2027 | 0.0096 | 3.0244 | 0.0174 | — | — | — | — |
| los | current_hgb | 5 | 81613 | True | 0.0000 | 2.2123 | 0.0113 | 3.0607 | 0.0097 | — | — | — | — |
| los | dummy | 5 | 81613 | True | 0.0000 | 2.2610 | 0.0125 | 3.0156 | 0.0165 | — | — | — | — |
| readmission | catboost_depth5 | 5 | 79655 | True | 231.4324 | — | — | — | — | 0.4472 | 0.0048 | 0.2339 | 0.0117 |
| readmission | catboost_depth7 | 5 | 79655 | True | 320.1955 | — | — | — | — | 0.4505 | 0.0055 | 0.2350 | 0.0132 |
| readmission | current_rf | 5 | 79655 | True | 0.0000 | — | — | — | — | 0.4334 | 0.0060 | 0.2181 | 0.0083 |
| readmission | dummy | 5 | 79655 | True | 0.0000 | — | — | — | — | 0.2300 | 0.0000 | 0.1152 | 0.0000 |

## Phạm vi và diễn giải

Validation limit: `None` mỗi fold. Folds được yêu cầu: `[0, 1, 2, 3, 4]`.
Pilot và lượt chưa đủ năm fold không được chọn để thay mô hình đang phục vụ.
LOS dùng trung vị dự báo của TabICL/TabPFN hoặc objective MAE của CatBoost. LOS chỉ có tám biến nhập viện.
Tái nhập viện báo cáo Macro-F1 và Average Precision lớp `<30`; điểm mô hình chưa phải xác suất lâm sàng đã hiệu chỉnh.
Baseline và mô hình hiện tại được đối chiếu trên chính những dòng validation đó, dùng dự báo đã lưu của run gốc.
Các checkpoint và dữ liệu ngữ cảnh nằm ngoài Git; báo cáo chỉ chứa số liệu tổng hợp.
