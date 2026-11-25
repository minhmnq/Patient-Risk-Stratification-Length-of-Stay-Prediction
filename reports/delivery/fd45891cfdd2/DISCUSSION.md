# Phân tích bổ sung và hướng dẫn trình bày

Run gốc: `fd45891cfdd2`. Phần này sử dụng kết quả đã cố định và không chọn lại mô hình theo test. Bảng tổng hợp và biểu đồ nằm cùng thư mục, có thể đọc mà không cần huấn luyện lại.

## 1. Mạch trình bày theo CRISP-DM

**Business understanding.** Bệnh viện có hai câu hỏi ở hai thời điểm khác nhau: số ngày nằm viện lúc tiếp nhận và trạng thái tái nhập viện lúc xuất viện. Phân cụm mô tả hồ sơ đầu vào, luật kết hợp mô tả bệnh được ghi cùng lượt. Đơn vị phân tích là lượt, đơn vị chia tập là bệnh nhân.

**Data understanding.** Nguồn UCI có 101.766 lượt của 71.518 người. Phải trình bày giới hạn chọn mẫu 1–14 ngày, nhiều lượt của một người, dữ liệu thiếu và ý nghĩa `None` ở xét nghiệm. Kiểm tra hai mã định danh và từ điển mã trước khi mã hóa.

**Data preparation.** Có một bảng gán bệnh nhân development/test dùng chung, lọc cohort riêng sau đó. Đầu vào LOS chỉ gồm tám biến nhập viện. Không dùng chẩn đoán khi chưa có thời điểm ghi. Bộ biến đổi học trong phần train của từng fold.

**Modeling.** Baseline giúp xác định giá trị gia tăng. Các mô hình bắt buộc là Decision Tree/Random Forest cho phân lớp, Ridge/Random Forest cho hồi quy. Phân cụm dùng Gower + K-Medoids trên mẫu; luật dùng FP-Growth hai cấp chẩn đoán. Ngân sách tìm kiếm giới hạn để đáp ứng một tuần.

**Evaluation.** Dùng cùng 5 fold bệnh nhân trong từng bài toán; chọn bằng Macro-F1 hoặc MAE. Chốt trước khi xem test. Phân biệt trung bình fold với chỉ số OOF gộp. Khoảng tin cậy bootstrap theo bệnh nhân phản ánh phụ thuộc lượt trong cùng người ở mức chỉ số tổng thể.

**Delivery.** Mã nguồn, cấu hình, khóa phiên bản, notebook đã chạy, báo cáo, bảng, biểu đồ và checksum nằm trong gói bàn giao. Các kết quả lâm sàng chỉ là giả thuyết trên dữ liệu lịch sử.

## 2. Bằng chứng về dự báo tái nhập viện

Mô hình `random_forest_balanced` được chọn trên development. Macro-F1 test là **0.4262**, so với **0.2329** của dummy. AP lớp sớm là **0.2092**, mốc prevalence là **0.1086**. AP phản ánh chất lượng xếp hạng, còn precision/recall của nhãn cứng phản ánh quyết định argmax hiện tại. Không thể thay thế các chỉ số này bằng accuracy rồi kết luận nhận diện lớp hiếm tốt.

### Biến mà mô hình phụ thuộc trên development validation

Học lại đúng cấu hình đã chọn bằng bốn fold development; hoán vị biến trên mẫu tối đa 4.000 lượt của fold còn lại, ba lần lặp. Đây là mô tả sau khi chọn cấu hình bằng CV, không phải ước lượng chất lượng độc lập mới. Tập test không tham gia phép học/hoán vị này. Hoán vị ở cấp biến gốc, gồm cả các mức danh mục trước one-hot.

| feature | f1_decrease_mean | f1_decrease_std |
| --- | --- | --- |
| number_inpatient | 0.0336 | 0.0038 |
| discharge_disposition_id | 0.0138 | 0.0046 |
| number_outpatient | 0.0066 | 0.0019 |
| number_emergency | 0.0064 | 0.0016 |
| admission_source_id | 0.0022 | 0.0014 |
| number_diagnoses | 0.0008 | 0.0009 |
| glimepiride | 0.0005 | 0.0007 |
| tolazamide | 0.0000 | 0.0000 |
| troglitazone | 0.0000 | 0.0000 |
| chlorpropamide | 0.0000 | 0.0000 |
| acetohexamide | 0.0000 | 0.0000 |
| miglitol | 0.0000 | 0.0000 |

![Permutation importance](figures/permutation_importance.png)

Giảm F1 âm hoặc gần 0 có thể do nhiễu lấy mẫu, biến ít hữu ích với mô hình này hoặc thông tin trùng với biến khác. SD qua ba hoán vị chỉ mô tả độ dao động, không phải khoảng tin cậy. Biến quan trọng không chứng minh nguyên nhân tái nhập viện. Không dùng kết quả này để loại biến rồi chọn lại trên test.

### Phân tích lỗi theo nhóm của mô hình cố định

| feature | group | encounters | patients | early_events | macro_f1 | early_precision | early_recall | small_group |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| age | 0-39 | 1262 | 894 | 129 | 0.4379 | 0.2030 | 0.4186 | False |
| age | 40-59 | 5351 | 3906 | 549 | 0.4523 | 0.2165 | 0.3880 | False |
| age | 60-79 | 9418 | 6729 | 1017 | 0.4213 | 0.1822 | 0.4513 | False |
| age | 80-99 | 3657 | 2613 | 444 | 0.3813 | 0.1668 | 0.5338 | False |
| prior_inpatient | 0 | 13252 | 12518 | 1095 | 0.4090 | 0.1603 | 0.2447 | False |
| prior_inpatient | 1 | 3733 | 3434 | 485 | 0.3293 | 0.1527 | 0.4742 | False |
| prior_inpatient | 2+ | 2703 | 1521 | 559 | 0.2655 | 0.2311 | 0.8318 | False |

![Recall theo tiền sử](figures/early_recall_subgroups.png)

Các bảng đầy đủ còn có giới tính, chủng tộc và loại nhập viện. `small_group=True` nghĩa là ít hơn 100 lượt, không phải kiểm định thống kê. Chưa có khoảng tin cậy theo nhóm và chưa điều chỉnh các khác biệt đồng thời giữa nhóm. Không kết luận công bằng hay bất công chỉ từ chênh lệch điểm này. Một người có thể có nhiều lượt, thậm chí thuộc nhiều nhóm tuổi hoặc tiền sử.

## 3. Vì sao cần báo cáo cả kết quả LOS kém baseline

| model | selected_by_cv | encounters | patients | mae | rmse |
| --- | --- | --- | --- | --- | --- |
| dummy | True | 20153 | 14304 | 2.2542 | 2.9933 |
| random_forest | False | 20153 | 14304 | 2.2815 | 2.9125 |
| ridge_1 | False | 20153 | 14304 | 2.2915 | 2.9220 |

| model | group | encounters | mae | rmse | mae_minus_baseline |
| --- | --- | --- | --- | --- | --- |
| dummy | 1-3 | 9772 | 1.9223 | 2.0827 | 0.0000 |
| dummy | 4-7 | 7312 | 1.1346 | 1.5651 | 0.0000 |
| dummy | 8-14 | 3069 | 5.9782 | 6.2600 | 0.0000 |
| random_forest | 1-3 | 9772 | 2.2133 | 2.4094 | 0.2910 |
| random_forest | 4-7 | 7312 | 1.0813 | 1.3849 | -0.0532 |
| random_forest | 8-14 | 3069 | 5.3580 | 5.7139 | -0.6202 |
| ridge_1 | 1-3 | 9772 | 2.2283 | 2.4109 | 0.3060 |
| ridge_1 | 4-7 | 7312 | 1.0604 | 1.3590 | -0.0741 |
| ridge_1 | 8-14 | 3069 | 5.4260 | 5.7583 | -0.5522 |

Dummy dự báo trung vị phù hợp với mục tiêu MAE. Ridge và Random Forest trong lượt này tối ưu sai số bình phương, nên có thể cải thiện RMSE mà không cải thiện MAE. Tám biến nhập viện cũng thiếu thông tin mức độ nặng và diễn tiến bệnh. Đây là các giải thích hợp lý cho kết quả, chưa tách được đóng góp riêng của mỗi yếu tố.

Các nhóm LOS thực tế chỉ phục vụ phân tích lỗi, không làm đặc trưng. Không thêm số xét nghiệm hoặc thuốc cuối đợt để giảm sai số của mô hình nhập viện. Nếu mở rộng, có thể thử hồi quy trung vị trên development; test cũ đã được xem nên phải mô tả rõ lịch sử phát triển và giới hạn kiểm chứng.

## 4. Cụm ổn định không đồng nghĩa tầng rủi ro hữu ích

Biểu diễn `log1p` có ARI cao hơn qua các mẫu. Tuy nhiên tỷ lệ tái nhập viện giữa các cụm vẫn gần nhau và thứ tự không lặp lại hoàn toàn trên test. ARI đo mức nhất quán của phân nhóm, Silhouette đo hình học theo khoảng cách đã chọn, còn khả năng phân tầng rủi ro cần thêm bằng chứng kết cục. Chúng trả lời các câu hỏi khác nhau.

Đặc trưng danh nghĩa có thể tạo mức khác biệt lớn hơn các chênh lệch nhỏ của biến đếm sau min–max. Cần trình bày cả hồ sơ nhân khẩu học và hành chính của cụm để tránh đặt tên y khoa quá mức. Số bệnh nhân của các cụm có thể chồng lấp; chỉ tổng số lượt mới cộng trực tiếp được.

## 5. Ý nghĩa của kết quả luật kết hợp

Ở cấp nhóm bệnh, không có luật đạt toàn bộ ngưỡng. Ở cấp mã chi tiết, 411 → 414 lặp lại trên test. Độ chi tiết của biểu diễn có ảnh hưởng: hai mã này cùng thuộc tuần hoàn nên trở thành một phần tử khi tạo tập nhóm rộng. Support phải dùng đúng số giỏ không rỗng của từng cấp, kể cả giỏ chỉ có một phần tử.

Luật mô tả các mã được ghi cùng lượt trong ba trường công bố. Dữ liệu không chứa toàn bộ bệnh đi kèm và không chứng minh trình tự bệnh hoặc nhân quả. Cần đọc lift cùng support count; lift cao đơn lẻ không đủ để suy ra ý nghĩa lâm sàng.

## 6. Gợi ý bố cục thuyết trình

1. Câu hỏi nghiên cứu và hai thời điểm dự báo.
2. Nguồn dữ liệu, thiếu dữ liệu, lượt lặp và chia theo người.
3. Tiền xử lý, danh sách biến và các biện pháp chống rò rỉ.
4. Gower/K-Medoids và kết quả độ ổn định.
5. FP-Growth: không có luật cấp nhóm và luật chi tiết được kiểm chứng.
6. Phân lớp: baseline, CV, test, confusion matrix, precision/recall/AP.
7. LOS: MAE/RMSE, baseline thắng và lỗi ở lượt dài.
8. Biến quan trọng, các nhóm dễ sai và giới hạn.
9. Kết luận có bằng chứng và cách chạy lại.

## 7. Nguồn phương pháp

- [UCI Diabetes 130-US Hospitals](https://doi.org/10.24432/C5230J).
- [Strack và cộng sự](https://pmc.ncbi.nlm.nih.gov/articles/PMC3996476/).
- [scikit-learn: grouped cross-validation](https://scikit-learn.org/stable/modules/cross_validation.html).
- [scikit-learn: permutation importance](https://scikit-learn.org/stable/modules/permutation_importance.html).
- [mlxtend: FP-Growth](https://rasbt.github.io/mlxtend/user_guide/frequent_patterns/fpgrowth/).

## Đối chứng bổ sung trên năm fold phát triển

Cây quyết định dùng cùng các lượt để so trọng số lớp. Với cả cây và Ridge, `separate` giữ ba số lượt tiền sử, còn `sum` thay chúng bằng tổng.

| class_weight | prior_features | macro_f1_mean | macro_f1_std | early_ap_mean |
| --- | --- | --- | --- | --- |
| balanced | separate | 0.4204 | 0.0100 | 0.2038 |
| unweighted | separate | 0.3855 | 0.0047 | 0.1931 |
| balanced | sum | 0.4091 | 0.0162 | 0.1900 |

| model | prior_features | mae_mean | mae_std | rmse_mean |
| --- | --- | --- | --- | --- |
| ridge_1 | separate | 2.3005 | 0.0071 | 2.9424 |
| ridge_1 | sum | 2.3073 | 0.0063 | 2.9493 |

Xem [kết quả từng fold](development_comparison_folds.csv), [số người và số lượt theo điều kiện lọc](cohort_audit.csv) và [tỷ lệ thiếu theo từng mẫu số](missingness_by_cohort.csv).


## 8. Phần phát triển tiếp: LOS tối ưu MAE

| model | mae_mean | mae_std | rmse_mean | rmse_std |
| --- | --- | --- | --- | --- |
| hgb_absolute_15 | 2.2123 | 0.0113 | 3.0607 | 0.0097 |
| hgb_absolute_7 | 2.2174 | 0.0122 | 3.0654 | 0.0244 |
| hgb_absolute_regularized | 2.2186 | 0.0134 | 3.0692 | 0.0151 |
| dummy | 2.2610 | 0.0125 | 3.0156 | 0.0165 |

Phần này được thực hiện sau lượt test gốc, chỉ dùng development và đúng các fold đã lưu. Cải thiện MAE đi cùng RMSE cao hơn; chưa có điểm test cho mô hình mở rộng. Xem [báo cáo riêng](los_extension/REPORT.md). Mô hình gốc và kết quả kiểm chứng ban đầu không được thay thế bằng kết quả CV mới.
