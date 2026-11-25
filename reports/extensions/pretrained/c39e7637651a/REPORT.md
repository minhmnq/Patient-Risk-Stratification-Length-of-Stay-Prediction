# So sánh mô hình trên đầy đủ development validation

Không tính lại chỉ số test. Dùng đúng fold bệnh nhân và biến theo thời điểm của run gốc.
Ngữ cảnh pretrained được lấy mẫu theo bệnh nhân, không dùng nhãn để chọn mẫu. Số lượt ngữ cảnh được ghi ở từng dòng; đây là cấu hình giới hạn tài nguyên, không phải pretrained dùng toàn bộ dữ liệu học.

## Kết quả hiện có

| task | model | folds_complete | validation_rows | selection_eligible | seconds | mae_mean | mae_std | rmse_mean | rmse_std | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| los | catboost_gpu_d5_600 | 5 | 81613 | True | 12.6259 | 2.2083 | 0.0115 | 3.0148 | 0.0159 | — | — | — | — |
| los | catboost_gpu_d6_1200 | 5 | 81613 | True | 18.2108 | 2.2059 | 0.0114 | 3.0155 | 0.0166 | — | — | — | — |
| los | catboost_gpu_d6_800 | 5 | 81613 | True | 12.7134 | 2.2049 | 0.0116 | 3.0160 | 0.0167 | — | — | — | — |
| los | catboost_gpu_d7_800 | 5 | 81613 | True | 14.5276 | 2.2038 | 0.0113 | 3.0192 | 0.0164 | — | — | — | — |
| los | catboost_gpu_d8_1000 | 5 | 81613 | True | 20.1495 | 2.2033 | 0.0114 | 3.0202 | 0.0167 | — | — | — | — |
| los | catboost_gpu_d8_600 | 5 | 81613 | True | 12.8118 | 2.2052 | 0.0117 | 3.0175 | 0.0160 | — | — | — | — |
| los | dummy | 5 | 81613 | True | 0.0000 | 2.2610 | 0.0125 | 3.0156 | 0.0165 | — | — | — | — |
| readmission | catboost_gpu_d5_600 | 5 | 79655 | True | 19.8905 | — | — | — | — | 0.4480 | 0.0056 | 0.2365 | 0.0106 |
| readmission | catboost_gpu_d6_1200 | 5 | 79655 | True | 31.8762 | — | — | — | — | 0.4510 | 0.0053 | 0.2384 | 0.0110 |
| readmission | catboost_gpu_d6_800 | 5 | 79655 | True | 22.4536 | — | — | — | — | 0.4516 | 0.0045 | 0.2368 | 0.0109 |
| readmission | catboost_gpu_d7_800 | 5 | 79655 | True | 27.8797 | — | — | — | — | 0.4531 | 0.0044 | 0.2354 | 0.0113 |
| readmission | catboost_gpu_d8_1000 | 5 | 79655 | True | 44.9692 | — | — | — | — | 0.4552 | 0.0042 | 0.2338 | 0.0113 |
| readmission | catboost_gpu_d8_600 | 5 | 79655 | True | 28.3474 | — | — | — | — | 0.4529 | 0.0045 | 0.2366 | 0.0107 |
| readmission | current_rf | 5 | 79655 | True | 0.0000 | — | — | — | — | 0.4334 | 0.0060 | 0.2181 | 0.0083 |
| readmission | dummy | 5 | 79655 | True | 0.0000 | — | — | — | — | 0.2300 | 0.0000 | 0.1152 | 0.0000 |

## Phạm vi và diễn giải

Validation limit: `None` mỗi fold. Folds được yêu cầu: `[0, 1, 2, 3, 4]`.
Pilot và lượt chưa đủ năm fold không được chọn để thay mô hình đang phục vụ.
LOS dùng trung vị dự báo của TabICL/TabPFN hoặc objective MAE của CatBoost. LOS chỉ có tám biến nhập viện.
Tái nhập viện báo cáo Macro-F1 và Average Precision lớp `<30`; điểm mô hình chưa phải xác suất lâm sàng đã hiệu chỉnh.
Baseline và mô hình hiện tại được đối chiếu trên chính những dòng validation đó, dùng dự báo đã lưu của run gốc.
Các checkpoint và dữ liệu ngữ cảnh nằm ngoài Git; báo cáo chỉ chứa số liệu tổng hợp.
