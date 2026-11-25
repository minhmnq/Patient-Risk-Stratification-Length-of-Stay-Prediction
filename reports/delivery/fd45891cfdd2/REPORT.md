# Kết quả thực nghiệm Patient Risk

Báo cáo được sinh từ các tệp kết quả của cùng một lần chạy. Kết quả áp dụng cho dữ liệu UCI lịch sử, với thời gian nằm viện được chọn trong khoảng 1–14 ngày.

## Nguồn dữ liệu và quy trình

Nguồn: [UCI Diabetes 130-US Hospitals](https://doi.org/10.24432/C5230J), giấy phép CC BY 4.0. Mã nguồn, cấu hình, phiên bản thư viện và hash dữ liệu được ghi trong `manifest.json`. Chia 80/20 theo bệnh nhân, seed 42; mọi mô hình được chọn trên development bằng 5-fold CV theo bệnh nhân. Các mô hình được đánh giá trên test là cấu hình tốt nhất trong từng họ mô hình theo CV, cùng baseline. Test không tham gia chọn cấu hình. Khoảng tin cậy dùng bootstrap theo bệnh nhân, chỉ số vẫn tính theo lượt.

| split | cohort | encounters | patients | label_<30 | label_>30 | label_NO |
| --- | --- | --- | --- | --- | --- | --- |
| all | LOS_and_clustering | 101766 | 71518 | 11357 | 35545 | 54864 |
| all | readmission | 99343 | 69990 | 11314 | 35502 | 52527 |
| development | LOS_and_clustering | 81613 | 57214 | 9206 | 28557 | 43850 |
| development | readmission | 79655 | 56003 | 9175 | 28521 | 41959 |
| test | LOS_and_clustering | 20153 | 14304 | 2151 | 6988 | 11014 |
| test | readmission | 19688 | 13987 | 2139 | 6981 | 10568 |

![Phân bố dữ liệu](figures/source_distributions.png)

![Thiếu dữ liệu](figures/missingness.png)


## Tái nhập viện khi xuất viện

Mô hình chọn bằng CV: **random_forest_balanced**. Tiêu chí: `macro_f1_mean`.

### Development CV: trung bình và độ lệch chuẩn

| model | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- |
| random_forest_balanced | 0.4334 | 0.0060 | 0.2181 | 0.0083 |
| decision_tree | 0.4204 | 0.0100 | 0.2038 | 0.0090 |
| random_forest | 0.3555 | 0.0030 | 0.2131 | 0.0079 |
| dummy | 0.2300 | 0.0000 | 0.1152 | 0.0000 |

### Test trên bệnh nhân giữ lại

| model | selected_by_cv | encounters | patients | macro_f1 | early_ap | early_prevalence |
| --- | --- | --- | --- | --- | --- | --- |
| random_forest_balanced | True | 19688 | 13987 | 0.4262 | 0.2092 | 0.1086 |
| decision_tree | False | 19688 | 13987 | 0.3989 | 0.1815 | 0.1086 |
| dummy | False | 19688 | 13987 | 0.2329 | 0.1086 | 0.1086 |

Khoảng tin cậy percentile 95%; delta = mô hình chọn trừ dummy.

| metric | lower_95 | upper_95 | delta_lower_95 | delta_upper_95 |
| --- | --- | --- | --- | --- |
| macro_f1 | 0.4190 | 0.4334 | 0.1856 | 0.2012 |
| early_ap | 0.1911 | 0.2287 | 0.0842 | 0.1178 |
| early_prevalence | 0.1035 | 0.1129 | 0.0000 | 0.0000 |

Chênh lệch theo chiều cải thiện ở macro_f1: **0.1933**. Đánh giá độ chắc chắn bằng khoảng tin cậy của delta ở trên; không suy ra hiệu quả triển khai lâm sàng từ một lần chia dữ liệu.


### Chỉ số từng lớp

| class | precision | recall | f1-score | support |
| --- | --- | --- | --- | --- |
| <30 | 0.1855 | 0.4502 | 0.2628 | 2139.0000 |
| >30 | 0.4614 | 0.3348 | 0.3880 | 6981.0000 |
| NO | 0.6655 | 0.5941 | 0.6278 | 10568.0000 |

![Ma trận nhầm lẫn](figures/confusion_matrix.png)

![Precision recall](figures/early_precision_recall.png)


## Số ngày nằm viện khi nhập viện

Mô hình chọn bằng CV: **dummy**. Tiêu chí: `mae_mean`.

### Development CV: trung bình và độ lệch chuẩn

| model | mae_mean | mae_std | rmse_mean | rmse_std |
| --- | --- | --- | --- | --- |
| dummy | 2.2610 | 0.0125 | 3.0156 | 0.0165 |
| random_forest | 2.2932 | 0.0061 | 2.9345 | 0.0146 |
| ridge_1 | 2.3005 | 0.0071 | 2.9424 | 0.0135 |
| ridge_10 | 2.3008 | 0.0071 | 2.9425 | 0.0138 |
| ridge_100 | 2.3015 | 0.0071 | 2.9429 | 0.0142 |

### Test trên bệnh nhân giữ lại

| model | selected_by_cv | encounters | patients | mae | rmse |
| --- | --- | --- | --- | --- | --- |
| dummy | True | 20153 | 14304 | 2.2542 | 2.9933 |
| random_forest | False | 20153 | 14304 | 2.2815 | 2.9125 |
| ridge_1 | False | 20153 | 14304 | 2.2915 | 2.9220 |

Khoảng tin cậy percentile 95%; delta = mô hình chọn trừ dummy.

| metric | lower_95 | upper_95 | delta_lower_95 | delta_upper_95 |
| --- | --- | --- | --- | --- |
| mae | 2.2261 | 2.2882 | 0.0000 | 0.0000 |
| rmse | 2.9540 | 3.0364 | 0.0000 | 0.0000 |

Chênh lệch theo chiều cải thiện ở mae: **0.0000**. Đánh giá độ chắc chắn bằng khoảng tin cậy của delta ở trên; không suy ra hiệu quả triển khai lâm sàng từ một lần chia dữ liệu.


### Sai số theo LOS thực tế

| los_group | n | mae | rmse |
| --- | --- | --- | --- |
| 1-3 | 9772 | 1.9223 | 2.0827 |
| 4-7 | 7312 | 1.1346 | 1.5651 |
| 8-14 | 3069 | 5.9782 | 6.2600 |

![Sai số LOS](figures/los_group_error.png)


## Phân cụm hồ sơ nhập viện

K-Medoids dùng cập nhật luân phiên gán cụm/medoid (không phải PAM swap). Thang đo Gower học trên development và cố định giữa các mẫu. Mỗi biến thể thử k=2..6, ba seed, mẫu huấn luyện và mẫu đánh giá 2.000 lượt. Chọn theo Silhouette trong các cấu hình có ARI trung bình ≥0,5 và cụm nhỏ nhất ≥2%; nếu không có, dùng Silhouette và gắn cờ thiếu ổn định. Không dùng kết cục để chọn cụm. Biến thể raw là kết quả chính, log1p là kiểm tra độ nhạy.


### raw: k=6, seed=43

| k | silhouette_mean | silhouette_std | ari_mean | min_cluster_fraction |
| --- | --- | --- | --- | --- |
| 2 | 0.3352 | 0.0285 | 0.0049 | 0.2290 |
| 3 | 0.2966 | 0.0892 | 0.2488 | 0.1675 |
| 4 | 0.3601 | 0.0463 | 0.4926 | 0.0830 |
| 5 | 0.3552 | 0.0375 | 0.4299 | 0.0630 |
| 6 | 0.3608 | 0.0400 | 0.4946 | 0.0305 |

Không có cấu hình vượt điều kiện ổn định: True. Thứ tự tỷ lệ tái nhập viện giống nhau giữa development và test: False. Đây là đối chiếu mô tả, không phải bằng chứng đủ về phân tầng rủi ro.

| split | cluster | encounters | patients | eligible_readmission_encounters | early_events | early_rate | age_mode | admission_type_id_mode | number_inpatient_mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development | 0 | 20464 | 15335 | 19806 | 2311 | 0.1167 | [70-80) | 1 | 0.6745 |
| development | 1 | 8631 | 7114 | 8490 | 985 | 0.1160 | [60-70) | 2 | 0.6613 |
| development | 2 | 4140 | 3514 | 4094 | 434 | 0.1060 | [50-60) | 3 | 0.5575 |
| development | 3 | 24675 | 17775 | 23973 | 2896 | 0.1208 | [70-80) | 1 | 0.7140 |
| development | 4 | 18196 | 15462 | 17951 | 1949 | 0.1086 | [70-80) | 3 | 0.5277 |
| development | 5 | 5507 | 4187 | 5341 | 600 | 0.1123 | [70-80) | 6 | 0.6083 |
| test | 0 | 5029 | 3790 | 4881 | 563 | 0.1153 | [70-80) | 1 | 0.6359 |
| test | 1 | 2140 | 1753 | 2103 | 226 | 0.1075 | [60-70) | 2 | 0.6780 |
| test | 2 | 1079 | 905 | 1068 | 104 | 0.0974 | [50-60) | 3 | 0.5839 |
| test | 3 | 6116 | 4513 | 5951 | 669 | 0.1124 | [70-80) | 1 | 0.6615 |
| test | 4 | 4507 | 3841 | 4444 | 444 | 0.0999 | [70-80) | 3 | 0.4855 |
| test | 5 | 1282 | 1001 | 1241 | 133 | 0.1072 | [70-80) | 6 | 0.6076 |

### log1p: k=3, seed=43

| k | silhouette_mean | silhouette_std | ari_mean | min_cluster_fraction |
| --- | --- | --- | --- | --- |
| 2 | 0.2926 | 0.0643 | 0.1952 | 0.3665 |
| 3 | 0.3366 | 0.0008 | 0.8363 | 0.2485 |
| 4 | 0.3074 | 0.0729 | 0.6464 | 0.1550 |
| 5 | 0.2989 | 0.0796 | 0.4296 | 0.0640 |
| 6 | 0.3347 | 0.0619 | 0.5815 | 0.0680 |

Không có cấu hình vượt điều kiện ổn định: False. Thứ tự tỷ lệ tái nhập viện giống nhau giữa development và test: False. Đây là đối chiếu mô tả, không phải bằng chứng đủ về phân tầng rủi ro.

| split | cluster | encounters | patients | eligible_readmission_encounters | early_events | early_rate | age_mode | admission_type_id_mode | number_inpatient_mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development | 0 | 27608 | 20290 | 26801 | 3116 | 0.1163 | [70-80) | 1 | 0.6579 |
| development | 1 | 26679 | 22370 | 26274 | 2826 | 0.1076 | [70-80) | 3 | 0.5336 |
| development | 2 | 27326 | 19605 | 26580 | 3233 | 0.1216 | [70-80) | 1 | 0.7315 |
| test | 0 | 6729 | 5035 | 6544 | 730 | 0.1116 | [70-80) | 1 | 0.6184 |
| test | 1 | 6675 | 5569 | 6573 | 678 | 0.1031 | [70-80) | 3 | 0.5233 |
| test | 2 | 6749 | 4924 | 6571 | 731 | 0.1112 | [70-80) | 1 | 0.6872 |

![Chọn số cụm](figures/clustering_selection.png)


## Luật kết hợp

FP-Growth: support ≥2%, confidence ≥60%, lift >1,2. Mỗi lượt là một tập chẩn đoán phân biệt. Chốt luật trên development, chỉ tính lại chỉ số của những luật đó trên test. Giỏ rỗng bị loại; giỏ một phần tử vẫn thuộc mẫu số. Hai cấp phân tích có mẫu số riêng.


### Cấp group

Development: 79,827 giỏ hợp lệ; 1,786 giỏ rỗng; 32 luật ứng viên và 0 luật đạt toàn bộ ngưỡng. Số luật vượt riêng confidence: 0; vượt riêng lift: 0. Test: 19,704 giỏ hợp lệ.

Development:

Không có dòng dữ liệu đạt điều kiện.

Test của danh sách luật đã chốt:

Không có dòng dữ liệu đạt điều kiện.

### Cấp icd3

Development: 81,578 giỏ hợp lệ; 35 giỏ rỗng; 16 luật ứng viên và 1 luật đạt toàn bộ ngưỡng. Số luật vượt riêng confidence: 1; vượt riêng lift: 8. Test: 20,144 giỏ hợp lệ.

Development:

| antecedent | consequent | support_count | support | confidence | lift |
| --- | --- | --- | --- | --- | --- |
| 411 | 414 | 2155 | 0.0264 | 0.8320 | 6.8054 |

Test của danh sách luật đã chốt:

| antecedent | consequent | support_count | support | confidence | lift |
| --- | --- | --- | --- | --- | --- |
| 411 | 414 | 505 | 0.0251 | 0.8211 | 6.8835 |

## Rà soát ngoại lệ

IQR của số xét nghiệm/ngày học trên development: Q1=6.5000, Q3=18.3333, cận dưới=-11.2500, cận trên=36.0833. Đánh dấu 5,412 lượt development và 1,340 lượt test. Không tự động loại lượt: số xét nghiệm/ngày cao có thể hợp lệ; cần xem cả số xét nghiệm và số ngày gốc.

| encounter_id | time_in_hospital | num_lab_procedures | labs_per_day | decision |
| --- | --- | --- | --- | --- |
| 155216790 | 1 | 111 | 111.0000 | Keep: unusual value alone is not a verified data error |
| 36074274 | 1 | 97 | 97.0000 | Keep: unusual value alone is not a verified data error |
| 14483958 | 1 | 95 | 95.0000 | Keep: unusual value alone is not a verified data error |
| 78327066 | 1 | 94 | 94.0000 | Keep: unusual value alone is not a verified data error |
| 274842438 | 1 | 91 | 91.0000 | Keep: unusual value alone is not a verified data error |
| 90441498 | 1 | 90 | 90.0000 | Keep: unusual value alone is not a verified data error |
| 276233904 | 1 | 88 | 88.0000 | Keep: unusual value alone is not a verified data error |
| 341410814 | 1 | 88 | 88.0000 | Keep: unusual value alone is not a verified data error |
| 258068646 | 1 | 85 | 85.0000 | Keep: unusual value alone is not a verified data error |
| 133745040 | 1 | 84 | 84.0000 | Keep: unusual value alone is not a verified data error |

## Giới hạn và cách sử dụng kết quả

- Dữ liệu lịch sử 1999–2008; kết quả không xác nhận khả năng triển khai trên bệnh viện hiện tại.
- Các lượt lặp cùng bệnh nhân được giữ; chia tập và bootstrap theo bệnh nhân nhưng chỉ số tính theo lượt.
- NO là không ghi nhận lần tái nhập viện tiếp theo trong nguồn; có thể bỏ sót lượt ngoài hệ thống.
- Không có thời điểm ghi từng chẩn đoán; chẩn đoán không được dùng để dự báo LOS lúc nhập viện.
- Chỉ có ba trường chẩn đoán chi tiết; luật mô tả đồng xuất hiện, không chứng minh nhân quả.
- LOS bị giới hạn bởi chọn mẫu 1–14 ngày; không suy rộng sang các lượt dài hơn.
- Điểm số lớp chưa được hiệu chỉnh xác suất; không coi là xác suất lâm sàng đã xác nhận.
- Danh mục tham số được giới hạn để hoàn thành trong một tuần; chưa phải tìm kiếm tối ưu toàn diện.
