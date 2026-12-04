# Patient Risk Stratification and Length-of-Stay Prediction

## Dùng thử trực tuyến

**[Mở Patient Risk — web dùng chung](https://patient-risk-minhmnq.densecoati32.chatgpt.site)**

Bạn và bạn bè mở link bằng trình duyệt trên máy tính hoặc điện thoại. Không cần clone repo, cài Python, chạy file `.cmd` hay giữ máy của người chia sẻ bật. Bản web được triển khai trên hosting; các mô hình đã học được tải và chạy trong trình duyệt bằng Web Worker.

Giao diện có **5 chức năng thực sự tương tác**: dự báo số ngày nằm viện, phân lớp tái nhập viện, xếp nhóm hồ sơ, dự báo hàng loạt từ CSV và tra luật chẩn đoán. Mỗi biểu mẫu có dữ liệu giả để thử; kết quả dự báo có thể tải thành CSV. [Hướng dẫn dùng thử](docs/DEMO.md).

Lần đầu chạy tái nhập viện, trình duyệt tải thêm khoảng 1 MiB mô hình. Hồ sơ và CSV được tính ngay trong trình duyệt, không gửi lên máy chủ và không lưu vào cơ sở dữ liệu. Đây là demo nghiên cứu, không dùng để quyết định điều trị.

Phiên bản đang phục vụ dùng **CatBoost** đã qua CV 5 fold theo bệnh nhân: MAE LOS **2,2009 ngày**; Macro-F1 tái nhập viện **0,4505**, AP `<30` **0,2350**. Đây là chỉ số development sau lựa chọn, chưa có test độc lập mới. Xem [đối chiếu và điều kiện triển khai](reports/extensions/pretrained/452996191a04/PROMOTION.md). Các thử nghiệm pretrained TabICL/TabPFN được ghi riêng; không gọi CatBoost là pretrained.

Gửi cùng link trên cho mọi người: [cách chia sẻ](docs/SHARING.md). Nhóm phát triển vẫn có thể chạy bản Python tại máy theo [hướng dẫn chạy cục bộ](docs/DEMO.md#chạy-bản-python-tại-máy). Chi tiết đóng gói, đối chiếu mô hình và cập nhật hosting nằm trong [triển khai web](docs/DEPLOYMENT.md).

## Nội dung đồ án

Trên RTX 5080, ứng viên CatBoost đạt Macro-F1 tái nhập viện **0,4646** trong kiểm định chéo theo bệnh nhân. Recall của nhóm tái nhập viện dưới 30 ngày giảm từ **41,3% xuống 23,9%** so với bản đang phục vụ. Với dự báo số ngày nằm viện, CatBoost CPU vẫn có MAE thấp nhất trong các cấu hình đã thử. [Đối chứng GPU và kết quả theo lớp](reports/extensions/pretrained/f602114ac2b8/GPU_STUDY.md)

Mở rộng đầy đủ 5 fold trên GPU (Colab T4 cho 20 fold LOS + RTX 5080 cho 25 fold tái nhập viện, không chạm tập test gốc) đánh giá trọn 79.655/81.613 lượt validation cho **TabICLv2 Full Context (63k–65k dòng × 8 ensemble)**, **TabICLv2 + Skrub GapEncoder(12)** (`medical_specialty`: Macro-F1 **0,4589**, AP **0,2263**), **TabPFN v2**, **CatBoost GPU** và **LightGBM**: tổ hợp lồng 5 fold (`40% CatBoost GPU + 60% TabICLv2 Full`) đạt Macro-F1 **0,4647** và AP `<30` **0,2373** (Recall `<30` **31,38%**); riêng `catboost_gpu_d7_1200` đạt Macro-F1 **0,4540**, AP `<30` **0,2370** mà vẫn giữ Recall `<30` **39,92%** và sau hiệu chỉnh xác suất lồng giảm ECE từ **0,1807 xuống 0,0005** (Top-5% Lift **2,96×**). Phần này cũng bổ sung tối ưu hóa chuyên sâu theo 6 kiến trúc GPU (**tăng tốc 10,68×** và **giảm 95,9% đỉnh VRAM** cho TabICLv2 trên RTX 5080), khoảng dự báo LOS 80% Conformal (TabICLv2 độ phủ thực nghiệm **80,02%**), kiểm toán công bằng 4 phân nhóm, phân tích đường cong quyết định lâm sàng (DCA), kiểm chứng ablation nhãn cụm trong fold, đối chiếu FP-Growth/Apriori + Jaccard, giải thích TreeSHAP cục bộ và nâng cấp Web Demo cục bộ. [Báo cáo tổng hợp PDF/HTML](reports/FINAL_REPORT.html) · [Slide bảo vệ 12 trang](reports/DEFENSE_SLIDES.html) · [Tối ưu Đa GPU](docs/GPU_OPTIMIZATION.md) · [Báo cáo mở rộng GPU](reports/extensions/colab_ultra/SUMMARY_REPORT.md) · [Notebook 09 chạy sẵn](notebooks/09_gpu_calibration_conformal_shap.ipynb) · [Notebook tái lập Colab Ultra](notebooks/colab_ultra_full_benchmark.ipynb)

Đã hoàn thành năm lượt thực nghiệm với **TabICLv2, TabPFN v2 và CatBoost**, gồm 51 lần đánh giá mô hình/fold trên các fold bệnh nhân đã cố định. CatBoost vượt đối chiếu đầy đủ và được đưa vào bản dùng chung; các cấu hình pretrained đã thử chưa đủ bằng chứng để thay thế. Xem [kết quả pretrained và điều kiện nâng cấp demo](docs/PRETRAINED.md).

[Notebook 08](notebooks/08_pretrained_model_comparison.ipynb) bổ sung các bảng, biểu đồ và quyết định nâng cấp sau bộ notebook gốc; đã chạy sẵn, không cần tải weights hoặc dữ liệu bệnh nhân để đọc.

Đồ án CRISP-DM trên **Diabetes 130-US Hospitals (1999–2008)**: phân cụm hồ sơ nhập viện, khai phá chẩn đoán, rà soát ngoại lệ, phân lớp tái nhập viện ba lớp và hồi quy số ngày nằm viện.

Lượt thực nghiệm đầy đủ đầu tiên đã hoàn tất. Xem [kết quả và diễn giải](reports/RESULTS.md). Các giới hạn, bao gồm việc mô hình LOS chưa vượt baseline về MAE, được giữ nguyên trong báo cáo.

Bộ bàn giao gồm tám notebook, báo cáo và bảng tổng hợp. Các phép so sánh trọng số Decision Tree và cách gộp tiền sử dùng năm fold phát triển của thực nghiệm gốc. [Báo cáo thực nghiệm](reports/delivery/fd45891cfdd2/REPORT.md) · [Phân tích và hướng dẫn trình bày](reports/delivery/fd45891cfdd2/DISCUSSION.md) · [Kết quả đối chứng](reports/delivery/fd45891cfdd2/development_comparisons.csv) · [Bảng luồng dữ liệu](reports/delivery/fd45891cfdd2/cohort_audit.csv)

Đã bổ sung [mở rộng LOS trên development](reports/extensions/los/489de08c27f3/REPORT.md) và [công cụ dự báo CSV](docs/PREDICTION.md). Mô hình tối ưu sai số tuyệt đối giảm MAE CV từ 2,2610 xuống 2,2123 ngày; đây là thực nghiệm phát triển tiếp, chưa có đánh giá test độc lập cho mô hình mới. Kết quả test ban đầu giữ nguyên. [Notebook 06](notebooks/06_los_refinement_and_prediction.ipynb) trình bày phần mở rộng và demo trên dữ liệu giả.

## Kế hoạch tối đa 7 ngày

| Ngày | Công việc | Điều kiện hoàn thành |
| --- | --- | --- |
| 1 | Dữ liệu, ánh xạ mã, cohort, chia bệnh nhân, baseline | Đối chiếu số lượt/người và không giao bệnh nhân |
| 2 | Decision Tree và Random Forest phân lớp | 5 fold theo bệnh nhân, Macro-F1 và AP lớp `<30` |
| 3 | Ridge và Random Forest hồi quy | MAE/RMSE, chỉ dùng thông tin nhập viện |
| 4 | Gower + K-Medoids | k=2..6, ba seed, Silhouette và ARI |
| 5 | FP-Growth hai cấp, IQR | Chốt luật trên development, không ép phải có luật |
| 6 | Đóng băng lựa chọn, đánh giá test | Chỉ số, bảng, biểu đồ và bootstrap theo bệnh nhân |
| 7 | Báo cáo và kiểm tra tái lập | Chạy lại được bằng lệnh bên dưới |

Pipeline chạy liên tục các bước phụ thuộc và có thể hoàn thành sớm hơn. Không cần chờ sang ngày tiếp theo để chạy bước đã đủ đầu vào. Máy phải bật và tiến trình phải còn hoạt động. Nếu bị ngắt, chạy lại cùng lệnh để tái sử dụng checkpoint của các fold hoàn tất.

## Cài đặt

Môi trường đã kiểm tra trên Windows với Python 3.13.5. Phiên bản thư viện thực tế được khóa trong `requirements-lock.txt`. Tạo môi trường riêng:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -X utf8 -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -X utf8 -m pip install --no-deps -e .
```

Để chạy notebook và dựng gói bàn giao, cài thêm môi trường đã khóa (bao gồm cả các thư viện mô hình ở đúng phiên bản):

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pip install -r requirements-notebooks-lock.txt
```

Mở `.ipynb` bằng VS Code hoặc Jupyter với kernel `.venv`. Notebook đã có bảng và ảnh chạy sẵn; khi chạy lại chúng chỉ đọc kết quả tổng hợp và kiểm tra dữ liệu nếu có, không tự động huấn luyện lại toàn bộ mô hình.

Môi trường chưa có lock có thể cài bằng `pip install -e '.[test]'`, nhưng phiên bản kết quả sẽ khác và tạo run ID khác. Không cần GPU. Số luồng Random Forest mặc định là 4; chỉnh `n_jobs` trong cấu hình nếu cần.

## Chạy liên tục

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run.ps1
```

Script tải/kiểm tra dữ liệu, chạy tests, rồi chạy toàn bộ pipeline. Bất kỳ bước nào lỗi đều dừng với mã lỗi. Script chạy một chuỗi công việc hữu hạn, không phải dịch vụ nền.

Mặc định script chạy phân tích bổ sung, thực thi notebook của lượt gốc và tạo ZIP ở `dist/`. Cài `requirements-notebooks-lock.txt` để dựng gói. Chạy `scripts/run.ps1 -SkipDelivery` trong môi trường tối thiểu để xuất kết quả khoa học, gồm cả bảng luồng dữ liệu và đối chứng trên năm fold, vào `reports/runs/<run_id>/`.

Để kiểm tra SHA-256, các liên kết và thực thi từng notebook trực tiếp từ bản giải nén, dùng `.\.venv\Scripts\python.exe -X utf8 scripts/verify_delivery.py --run-id fd45891cfdd2 --portable`. Với lượt mới, thay mã bằng giá trị trong `reports/LATEST.txt`.

Các bước tương đương:

```powershell
.\.venv\Scripts\python.exe -m patient_risk.cli download
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -u -m patient_risk.cli all
.\.venv\Scripts\python.exe -X utf8 scripts/build_delivery.py --run-id fd45891cfdd2 --execute-notebooks
```

Thay `fd45891cfdd2` bằng ID trong `reports/LATEST.txt` khi có một lượt chạy mới. Script bàn giao kiểm tra hash mã huấn luyện, thư viện, dữ liệu và lựa chọn đã cố định trước khi đọc kết quả. Phân tích bổ sung không làm đổi ID thực nghiệm gốc.

Có thể chạy riêng các stage `prepare`, `develop`, `evaluate`, `report` thay cho `all`. `evaluate` yêu cầu đã có `frozen_development.json`; `report` yêu cầu đánh giá đã hoàn tất. Cấu hình khác dùng `--config đường_dẫn_tệp.json`. Khi mã nguồn, dữ liệu, Python hoặc thư viện thay đổi, run ID thay đổi để không trộn kết quả không tương thích.

## Đọc kết quả

`reports/LATEST.txt` chứa ID lần chạy gần nhất. Kết quả nằm trong `reports/runs/<run_id>/`:

| Tệp/thư mục | Nội dung |
| --- | --- |
| `status.json` | Trạng thái chạy hoặc lỗi gần nhất |
| `manifest.json` | Cấu hình, hash dữ liệu/mã nguồn và phiên bản thư viện |
| `patient_split.csv` | Gán bệnh nhân development/test dùng chung |
| `cohort_flow.csv` | Số lượt, bệnh nhân và nhãn sau từng điều kiện lọc |
| `feature_contract.json` | Danh sách biến theo thời điểm |
| `classification/`, `regression/` | Fold, checkpoint, lựa chọn, mô hình, dự báo và chỉ số |
| `clustering/` | Mẫu đánh giá, medoid, ARI/Silhouette, nhãn cụm và hồ sơ |
| `association/` | Tập phổ biến, luật ứng viên, luật đã chốt và kiểm chứng |
| `outliers.json`, `outlier_examples.csv` | Ngưỡng IQR và trường hợp rà soát |
| `figures/` | Biểu đồ PNG để dùng trong báo cáo |
| `REPORT.md` | Báo cáo thực nghiệm sinh từ kết quả thật |

Dữ liệu và đầu ra lớn được `.gitignore` bỏ qua. Khi bàn giao, chia sẻ run kết quả hoặc chạy lại từ nguồn UCI. Đường dẫn dự án có dấu và khoảng trắng được hỗ trợ.

`reports/delivery/<run_id>/` chứa bản tổng hợp có thể lưu Git. `dist/patient-risk-<run_id>.zip` chứa mã nguồn, tests, cấu hình, notebook và bản tổng hợp; không kèm `.venv`, dữ liệu gốc, dự báo từng lượt hay mô hình nhị phân. Tệp `.zip.sha256` đi kèm dùng để đối chiếu khi chia sẻ. Các mô hình đã học vẫn nằm trong run tại máy hiện tại.

## Thứ tự đọc notebook

| Notebook | Nội dung |
| --- | --- |
| `01_data_understanding.ipynb` | Nguồn, cohort, dữ liệu thiếu, biến theo thời điểm, tách bệnh nhân và ngoại lệ |
| `02_clustering.ipynb` | Gower, chọn k, ARI, hồ sơ cụm và giới hạn phân tầng |
| `03_association_rules.ipynb` | FP-Growth, mẫu số, luật nhóm bệnh và mã ICD chi tiết |
| `04_readmission.ipynb` | CV, OOF, test, precision/recall, biến quan trọng và lỗi theo nhóm |
| `05_length_of_stay.ipynb` | Danh sách biến nhập viện, baseline, MAE/RMSE và lỗi theo LOS thực tế |
| `06_los_refinement_and_prediction.ipynb` | Mô hình LOS tối ưu MAE trên development và demo suy luận từ CSV |
| `07_cluster_sensitivity.ipynb` | Độ ổn định của cụm khi thay đổi tập thuộc tính và khoảng tin cậy của tỷ lệ tái nhập viện |
| `08_pretrained_model_comparison.ipynb` | Pretrained, đối chứng CatBoost, bootstrap và bản web đã triển khai |
| `09_gpu_calibration_conformal_shap.ipynb` | Mở rộng Đa GPU, đo kiểm RTX 5080, hiệu chỉnh xác suất, DCA, công bằng phân nhóm, Conformal LOS & TreeSHAP (tự chứa, không cần GPU) |

Phân tích biến quan trọng học lại cấu hình đã chọn trên bốn fold development và đo hoán vị trên tối đa 4.000 lượt validation của fold còn lại (ba lần lặp). Đây là diễn giải sau chọn mô hình, không phải ước lượng hiệu quả độc lập. Các bảng nhóm trên test chỉ mô tả lỗi của mô hình cố định; nhóm ít hơn 100 lượt được gắn cờ và chưa có khoảng tin cậy riêng.

## Chạy phần mở rộng và demo

Sau khi đã có run gốc, lệnh sau chạy kiểm thử, thử ba cấu hình LOS dùng absolute error trên development, tạo demo và dựng lại bộ bàn giao.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_refinement.ps1 -BaseRun fd45891cfdd2
```

Hoặc chạy riêng:

```powershell
.\.venv\Scripts\python.exe -X utf8 -u -m patient_risk.experiments.los --base-run fd45891cfdd2
.\.venv\Scripts\python.exe -X utf8 -m patient_risk.serving.predict --base-run fd45891cfdd2 --task los --los-extension 489de08c27f3 --input examples/admission.csv --output artifacts/predictions/los.csv
```

Mỗi extension có ID theo cấu hình và mã nguồn. Thay ID bằng giá trị trong `reports/extensions/LOS_LATEST.txt` khi thay cấu hình. Kết quả tổng hợp ở `reports/extensions/los/<extension_id>/`; checkpoint và model ở `artifacts/los_extensions/<extension_id>/`. Không sử dụng kết quả test cũ để chọn mô hình mở rộng.

Các mẫu CSV nằm ở `examples/`, là dữ liệu giả. [Hướng dẫn dự báo](docs/PREDICTION.md) mô tả đầu vào, kết quả và checksum. Mô hình được chọn bằng CV của lượt đầu vẫn là mặc định; muốn dùng LOS mở rộng phải chỉ định `--los-extension`.

## Thiết kế thực nghiệm

- Giữ các lượt khác nhau của cùng một người. Chia `GroupShuffleSplit(test_size=0.2, random_state=42)` theo `patient_nbr`, trước khi lọc cohort riêng.
- Development dùng `StratifiedGroupKFold` cho phân lớp và `GroupKFold` cho hồi quy, đều 5 fold. Imputer, encoder và scaler fit riêng từng fold. ID và nhãn không làm đặc trưng.
- Baseline phân lớp dùng `DummyClassifier(strategy='prior')`; hồi quy dùng trung vị phần học. Chọn phân lớp bằng Macro-F1, hồi quy bằng MAE. Chặn LOS vào 1–14 trước khi tính chỉ số, không làm tròn.
- Mỗi họ mô hình chọn cấu hình tốt nhất bằng CV trước khi đánh giá test. Mô hình thắng chung cũng được xác định bằng CV; không chọn lại theo test.
- Khoảng tin cậy dùng 300 lần bootstrap theo bệnh nhân. Chênh lệch với dummy dùng cùng trọng số bootstrap cho hai mô hình; chỉ số vẫn tính theo lượt.
- K-Medoids cập nhật luân phiên bằng NumPy, không phải PAM swap. Có kiểm thử đối chiếu nghiệm vét cạn trên bài toán nhỏ. Cách này tránh phụ thuộc binary `scikit-learn-extra` trên Windows.
- Gower học thang đo trên development, cố định qua các mẫu. Tuổi chuẩn hóa theo 0..9. Thiếu dữ liệu bỏ qua theo cặp; Unknown/Invalid là một mức danh nghĩa. Không có biến nhị phân bất đối xứng trong danh sách nhập viện hiện tại.
- Phân cụm chính dùng biến đếm gốc; log1p là phân tích độ nhạy. Chọn k theo Silhouette trong các cấu hình có ARI trung bình ≥0,5 và cụm nhỏ nhất ≥2%; nếu không có, dùng Silhouette và gắn cờ. Chọn seed đại diện bằng ARI. Không dùng readmission để chọn cụm.
- FP-Growth dùng support ≥2%, confidence ≥60%, lift >1,2; kiểm tra support độc lập bằng đếm tổ hợp. Cấp nhóm bệnh và mã số ICD-9 ba chữ số có mẫu số riêng; chỉ kiểm chứng các luật đã chốt trên test.
- IQR số xét nghiệm/ngày phục vụ rà soát, không được đưa vào dự báo LOS. Không tự động xóa ngoại lệ hợp lệ.

## Cấu trúc mã nguồn

`data.py`: đọc dữ liệu, kiểm tra, ánh xạ, cohort và đặc trưng; `models.py`: CV và mô hình; `evaluation.py`: chỉ số và bootstrap; `clustering.py`: Gower/K-Medoids; `association.py`: FP-Growth; `reporting.py`: biểu đồ/báo cáo; `cli.py`: điều phối và checkpoint.

Bảng ánh xạ ICD-9 để đối chiếu: `configs/diagnosis_mapping.csv`. Mã thực thi và kiểm thử biên nằm trong `data.py` và `tests/test_methodology.py`.

## Giới hạn

Đây là thực nghiệm trên dữ liệu lịch sử, không phải hệ thống hỗ trợ quyết định lâm sàng đã xác nhận. Dữ liệu chỉ công bố ba trường chẩn đoán chi tiết, thiếu thời điểm ghi chẩn đoán và chỉ chọn LOS 1–14 ngày. `NO` không bảo đảm người bệnh không tái nhập viện ngoài hệ thống. Luật kết hợp không chứng minh nhân quả; điểm số lớp chưa được hiệu chỉnh xác suất. Chia theo bệnh nhân không thay thế kiểm chứng theo thời gian hoặc bệnh viện.

## Nguồn

- [UCI Diabetes 130-US Hospitals](https://doi.org/10.24432/C5230J), CC BY 4.0.
- [Strack và cộng sự, 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC3996476/).
- [scikit-learn: grouped cross-validation](https://scikit-learn.org/stable/modules/cross_validation.html).
- [Gower trong daisy](https://stat.ethz.ch/R-manual/R-devel/library/cluster/html/daisy.html).
- [mlxtend FP-Growth](https://rasbt.github.io/mlxtend/user_guide/frequent_patterns/fpgrowth/).
