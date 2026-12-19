# Kết quả lượt thực nghiệm đầu tiên

Ngày tổng hợp: 24/11/2026. Run ID: `fd45891cfdd2`. Dữ liệu: UCI Diabetes 130-US Hospitals, SHA-256 CSV `0689e7ec031237dc63031b938805c48377748761a3b26acab621567afa24df97`.

Pipeline đã hoàn tất trên toàn bộ dữ liệu: 45 lượt CV (9 cấu hình dự báo × 5 fold), học lại 6 mô hình đại diện các họ mô hình, 30 cấu hình phân cụm (2 biểu diễn × 5 giá trị k × 3 seed), FP-Growth hai cấp, bootstrap theo bệnh nhân và sinh 6 biểu đồ. Có 29 kiểm thử đạt, bao gồm kiểm thử toàn bộ pipeline và tái sử dụng checkpoint trên dữ liệu giả.

## Thiết kế và kiểm tra dữ liệu

- 101.766 lượt, 71.518 bệnh nhân, không trùng mã lượt.
- Development: 81.613 lượt/57.214 bệnh nhân. Test: 20.153 lượt/14.304 bệnh nhân.
- Phân lớp sau lọc tử vong/hospice: development 79.655 lượt/56.003 bệnh nhân; test 19.688 lượt/13.987 bệnh nhân.
- Không giao bệnh nhân giữa development và test; mọi bệnh nhân development chỉ thuộc một fold validation của mỗi bài toán.
- Danh sách biến theo thời điểm, các lựa chọn mô hình, cụm và luật được lưu trước khi đánh giá test. Không điều chỉnh mô hình theo kết quả test.

## Tái nhập viện

Random Forest có trọng số lớp được chọn bằng Macro-F1 CV: **0,4334 ± 0,0060**.

| Chỉ số test | Random Forest có trọng số | Baseline |
| --- | ---: | ---: |
| Macro-F1 | 0,4262 | 0,2329 |
| Average Precision của `<30` | 0,2092 | 0,1086 |

Khoảng tin cậy bootstrap theo bệnh nhân 95% của Macro-F1: **[0,4190; 0,4334]**. Khoảng tin cậy chênh lệch Macro-F1 so với baseline: **[0,1856; 0,2012]**. Dùng 300 lần lấy mẫu bootstrap, các chỉ số vẫn được tính theo lượt.

Recall lớp `<30` đạt **45,02%**, precision **18,55%**. Mô hình nhận diện được nhiều ca sớm hơn baseline luôn chọn NO, nhưng phần lớn dự báo `<30` vẫn là dương tính giả. Không diễn giải điểm số chưa hiệu chỉnh thành xác suất lâm sàng đã xác nhận.

## Số ngày nằm viện

| Mô hình | MAE test (ngày) | RMSE test (ngày) |
| --- | ---: | ---: |
| Dự báo trung vị phần học: 4 ngày | **2,2542** | 2,9933 |
| Random Forest | 2,2815 | **2,9125** |
| Ridge, alpha=1 | 2,2915 | 2,9220 |

Baseline được chọn bởi MAE CV thấp nhất. Hai mô hình phức tạp chưa vượt baseline theo tiêu chí chính, dù cải thiện RMSE. Một cách giải thích phù hợp với thiết kế là Ridge và Random Forest cấu hình hiện tại học theo sai số bình phương, trong khi trung vị tối ưu sai số tuyệt đối của dự báo hằng; ngoài ra, tám biến nhập viện cung cấp thông tin hạn chế. Đây là giải thích phương pháp, không phải bằng chứng rằng mọi mô hình LOS đều không thể cải thiện.

Với mô hình được chọn, MAE nhóm LOS 8–14 ngày là **5,9782 ngày** trên 3.069 lượt. Vì vậy cần nêu rõ hạn chế đối với các lượt nằm viện dài. Không thêm số xét nghiệm, số thuốc hay chẩn đoán cuối đợt vào đầu vào nhập viện để cải thiện chỉ số.

## Phân cụm

| Biểu diễn | k đã chọn | Silhouette trung bình | ARI trung bình | Kết luận |
| --- | ---: | ---: | ---: | --- |
| Biến đếm gốc | 6 | 0,3608 | 0,4946 | Không có k nào vượt ngưỡng ARI 0,5 đã đặt; gắn cờ thiếu ổn định |
| log1p biến tiền sử | 3 | 0,3366 | 0,8363 | Hồ sơ cụm ổn định hơn qua các seed |

Cả hai biểu diễn đều không lặp lại hoàn toàn thứ tự tỷ lệ tái nhập viện giữa development và test. Với log1p, tỷ lệ `<30` trên test ở cụm 0/1/2 lần lượt là **11,16% / 10,31% / 11,12%**. Hai cụm 0 và 2 rất gần nhau. Kết quả thích hợp để mô tả nhóm hồ sơ; chưa đủ bằng chứng xác lập các tầng rủi ro cao/trung bình/thấp ổn định.

Ví dụ, cụm 1 của log1p có loại nhập viện phổ biến là mã 3 (Elective), nguồn nhập viện phổ biến là mã 1 (Physician Referral), số lần nội trú năm trước trung bình trên test khoảng 0,523. Các cụm còn lại có mã nhập viện phổ biến là Emergency và nguồn Emergency Room; giới tính phổ biến cũng khác nhau giữa cụm 0 và 2. Những đặc điểm này giúp diễn giải cấu trúc, không chứng minh tác động nhân quả lên tái nhập viện. Số bệnh nhân riêng của các cụm không được cộng thành tổng bệnh nhân vì một người có thể có các lượt thuộc nhiều cụm.

## Luật chẩn đoán

Ở cấp nhóm bệnh, development có 79.827 giỏ hợp lệ, 32 luật ứng viên nhưng không có luật đạt đồng thời support ≥2%, confidence ≥60% và lift >1,2. Không hạ ngưỡng sau khi xem test.

Ở cấp mã số ICD-9 ba chữ số, luật **411 → 414** được chọn trên development và tiếp tục đạt các ngưỡng trên test:

| Tập | Giỏ hợp lệ | Số lượt hỗ trợ | Support | Confidence | Lift |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 81.578 | 2.155 | 2,64% | 83,20% | 6,8054 |
| Test | 20.144 | 505 | 2,51% | 82,11% | 6,8835 |

Diễn giải: trong các giao dịch test có mã 411, khoảng 82,11% cũng ghi nhận mã 414. Hai mã cùng thuộc nhóm tuần hoàn nên quan hệ này bị mất khi gộp thành tập nhóm bệnh rộng. Kết quả là đồng xuất hiện trong ba trường chẩn đoán được công bố; không suy ra 411 gây ra 414.

## Ngoại lệ và bàn giao

Ngưỡng IQR của số xét nghiệm/ngày được học trên development: Q1=6,5; Q3=18,3333; cận trên=36,0833. Có 5.412 lượt development và 1.340 lượt test được đánh dấu, nhưng không tự động loại lượt nào.

Báo cáo đầy đủ và biểu đồ: [REPORT.md](delivery/fd45891cfdd2/REPORT.md). Phần [phân tích bổ sung](delivery/fd45891cfdd2/DISCUSSION.md) có giải thích biến quan trọng trên development validation, lỗi theo nhóm và bố cục trình bày theo CRISP-DM. Các bản tổng hợp này được lưu cùng Git. Hướng dẫn chạy lại nằm trong [README](../README.md). Cấu hình giới hạn ngân sách trong một tuần nằm ở `configs/experiment.json`.

Notebook 01–05 trình bày chuỗi thực nghiệm gốc. Notebook 06–08 lần lượt trình bày mở rộng LOS, độ nhạy phân cụm và đối chứng pretrained/CatBoost. Gói ZIP ở `dist/` chứa mã nguồn, bảng số liệu và notebook đã thực thi.

## Lượt mở rộng LOS: chỉ trên development

Extension `489de08c27f3` đã thử ba cấu hình HistGradientBoostingRegressor tối ưu sai số tuyệt đối, dùng đúng năm fold và tám biến nhập viện cũ. Baseline được đối chiếu khớp dự báo trung vị từng fold của lượt đầu.

| Mô hình | MAE CV trung bình (ngày) | RMSE CV trung bình (ngày) |
| --- | ---: | ---: |
| Dummy trung vị | 2,2610 | 3,0156 |
| HistGradientBoosting absolute error, 15 lá | **2,2123** | 3,0607 |

MAE giảm khoảng **2,15%**, nhưng RMSE tăng. Đây là sự đánh đổi cần trình bày và kết quả CV dùng để chọn cấu hình, chưa phải kiểm chứng độc lập. Mô hình mới chưa được tính chỉ số trên test. Xem [báo cáo mở rộng](extensions/los/489de08c27f3/REPORT.md) và [notebook 06](../notebooks/06_los_refinement_and_prediction.ipynb).

Công cụ [dự báo CSV](../docs/PREDICTION.md) đã chạy trên ba đầu vào giả cho mô hình tái nhập viện, LOS ban đầu và LOS mở rộng. Các ví dụ minh họa khả năng nạp mô hình/xuất dự báo, không đo chất lượng trên dữ liệu mới.

Phân tích độ nhạy đã đối chiếu các cụm khi bỏ chủng tộc và khi bỏ cả chủng tộc lẫn giới tính trên tập phát triển. [Kết quả độ nhạy](delivery/fd45891cfdd2/cluster_sensitivity/REPORT.md)

## Đối chứng bổ sung theo đặc tả

Cả 25 lượt đánh giá dưới đây dùng lại đúng năm fold phát triển theo bệnh nhân. Bảng ghi trung bình theo fold. Các chỉ số của cấu hình đối chứng gốc được tái lập trên cùng bản ghi. [Kết quả từng fold](delivery/fd45891cfdd2/development_comparison_folds.csv)

| Mô hình | Cách dùng ba biến tiền sử | Macro-F1 | AP lớp dưới 30 ngày | MAE (ngày) | RMSE (ngày) |
| --- | --- | ---: | ---: | ---: | ---: |
| Decision Tree có trọng số lớp | Giữ riêng | 0,4204 | 0,2038 | — | — |
| Decision Tree không trọng số lớp | Giữ riêng | 0,3855 | 0,1931 | — | — |
| Decision Tree có trọng số lớp | Cộng thành một biến | 0,4091 | 0,1900 | — | — |
| Ridge, alpha = 1 | Giữ riêng | — | — | 2,3005 | 2,9424 |
| Ridge, alpha = 1 | Cộng thành một biến | — | — | 2,3073 | 2,9493 |

Dùng trọng số lớp tăng Macro-F1 của cây khoảng 0,0348. Giữ ba loại lượt khám riêng cho điểm tốt hơn phép cộng ở cả hai mô hình đã thử. Các số này là kết quả trên tập phát triển. [Trung bình và độ lệch chuẩn](delivery/fd45891cfdd2/development_comparisons.csv)

Lượt dựng lại giữ nguyên Macro-F1 kiểm thử của Random Forest và MAE của mô hình trung vị. MAE kiểm thử của Ridge là 2,291540 ngày, so với 2,291533 ngày trong lượt công bố ban đầu. Cả hai cùng làm tròn thành 2,2915 ngày.

Từ 101.766 lượt của 71.518 người, điều kiện phân lớp tái nhập viện giữ 99.343 lượt của 69.990 người. Sau lọc giỏ rỗng, phân tích nhóm bệnh giữ 99.531 lượt của 70.225 người và phân tích ICD-9 ba chữ số giữ 101.722 lượt của 71.496 người. Tỷ lệ thiếu của mỗi biến dùng số lượt trong chính tập và điều kiện lọc tương ứng làm mẫu số. [Luồng dữ liệu và nhãn](delivery/fd45891cfdd2/cohort_audit.csv) · [Tỷ lệ thiếu](delivery/fd45891cfdd2/missingness_by_cohort.csv)

## Cập nhật Mở rộng Đa GPU, Hiệu chỉnh Lâm sàng & Trình bày Tổng hợp

- Toàn bộ kết quả lượt đầu `fd45891cfdd2` và tập test gốc giữ nguyên không thay đổi.
- Các phần mở rộng chỉ trên 5 fold development đóng băng gồm tối ưu đa GPU (`gpu_profiles.py`, đo kiểm tăng tốc **10,68×** và giảm **95,9%** đỉnh VRAM trên RTX 5080), bổ sung `tabicl_topics_e8` (Skrub `GapEncoder(12)`), hiệu chỉnh Platt/Isotonic (ECE giảm xuống `0,0005`), Decision Curve Analysis, kiểm toán công bằng 4 phân nhóm, Conformal 80% LOS, TreeSHAP và nâng cấp Web Demo cục bộ.
- **Trạng thái kiểm thử hiện tại:** **143 kiểm thử đạt** (`pytest -q`, gồm cả kiểm thử parity Python–JS Web Worker `1e-10` và Mondrian Conformal LOS), xác minh toàn vẹn SHA-256 & liên kết (`scripts/verify_delivery.py --run-id fd45891cfdd2`) đạt, kèm tự động hóa GitHub Actions CI Python + Node.js ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)).
- **Tài liệu tổng hợp & trình bày:** [Báo cáo tổng hợp PDF/HTML](FINAL_REPORT.html) · [Slide bảo vệ 12 trang](DEFENSE_SLIDES.html) · [Tối ưu Đa GPU](../docs/GPU_OPTIMIZATION.md) · [Notebook 09](../notebooks/09_gpu_calibration_conformal_shap.ipynb) · [Báo cáo mở rộng GPU](extensions/colab_ultra/SUMMARY_REPORT.md)
