# Đặc tả bài tập lớn môn Khai phá và phân tích dữ liệu

## 1. Tổng quan đề tài và mục tiêu theo CRISP-DM

### Tên đề tài chính thức

* **Tiếng Anh** — *Patient Risk Stratification, Comorbidity Pattern Mining, and Readmission & Length-of-Stay Prediction from Electronic Health Records*
* **Tiếng Việt** — *Phân tầng rủi ro bệnh nhân, khai phá tổ hợp bệnh đi kèm và dự báo nguy cơ tái nhập viện cùng thời gian nằm viện từ hồ sơ bệnh án điện tử*

### Bối cảnh và câu hỏi nghiên cứu

Đồ án xét từng lượt điều trị nội trú của người bệnh đái tháo đường. Khi tiếp nhận, bệnh viện quan tâm đến số ngày người bệnh có thể cần giường. Khi xuất viện, câu hỏi chuyển thành khả năng người bệnh quay lại sớm. Dữ liệu của toàn đợt còn cho phép khảo sát những bệnh thường được ghi nhận cùng nhau. Đồ án vì vậy quy định riêng các biến có thể biết khi nhập viện, khi xuất viện và các biến dùng để mô tả hồi cứu.

| Câu hỏi | Bài toán khai phá | Đầu ra cần trình bày |
| --- | --- | --- |
| Các lượt nhập viện có hồ sơ ban đầu giống nhau có tỷ lệ tái nhập viện sớm khác nhau đến mức nào? | Phân cụm và mô tả rủi ro | Hồ sơ đại diện, số lượt và tỷ lệ tái nhập viện dưới 30 ngày của từng cụm |
| Những nhóm chẩn đoán nào thường xuất hiện cùng nhau trong một đợt điều trị? | Khai phá mẫu kết hợp | Tập bệnh phổ biến và luật bệnh → bệnh, kèm số lượt hỗ trợ, support, confidence và lift |
| Khi xuất viện, có thể dự báo trạng thái tái nhập viện nào được ghi nhận tiếp theo? | Phân lớp đa lớp | Một trong ba nhãn gốc cho mỗi lượt và điểm dự báo của lớp tái nhập viện sớm |
| Tại thời điểm nhập viện, có thể ước lượng số ngày nằm viện với sai số bao nhiêu? | Hồi quy | Số ngày dự báo cho từng lượt và sai số tính bằng ngày |

Phát hiện ngoại lệ phục vụ kiểm tra chất lượng dữ liệu cho bốn câu hỏi trên. CRISP-DM được áp dụng từ xác định câu hỏi, thấu hiểu và chuẩn bị dữ liệu đến mô hình hóa, đánh giá và bàn giao notebook cùng báo cáo.

---

## 2. Bộ dữ liệu và thống kê ban đầu

### Nguồn gốc và quy mô tập dữ liệu

Bộ **Diabetes 130-US Hospitals for Years 1999–2008** gồm các lượt nội trú tại Hoa Kỳ có ghi nhận đái tháo đường, làm xét nghiệm, dùng thuốc và nằm viện từ 1 đến 14 ngày. Tệp `diabetic_data.csv` có **101.766 lượt, 71.518 bệnh nhân và 50 cột**, gồm hai mã định danh và nhãn `readmitted`. `IDS_mapping.csv` giải nghĩa các mã nhập viện, xuất viện và nguồn tiếp nhận. Các kết luận về thời gian nằm viện chỉ áp dụng trong khoảng đã được chọn mẫu. [Bộ dữ liệu và từ điển biến UCI](https://doi.org/10.24432/C5230J)

### Kiểu thuộc tính và cách biểu diễn

| Kiểu thuộc tính | Ví dụ trong bộ dữ liệu | Quy ước |
| --- | --- | --- |
| Định danh | `encounter_id`, `patient_nbr` | Mã lượt dùng để kiểm tra trùng. Mã người bệnh dùng để chia tập và đếm số bệnh nhân. Cả hai nằm ngoài tập đặc trưng. |
| Phân loại danh nghĩa | `race`, `gender`, `medical_specialty`, `admission_type_id`, `admission_source_id`, `discharge_disposition_id` | Mã số hành chính biểu thị danh mục. Giữ một mức riêng cho giá trị chưa biết. |
| Chẩn đoán | `diag_1`, `diag_2`, `diag_3` | Đọc mã ICD-9-CM dưới dạng chuỗi để giữ phần thập phân và tiền tố chữ. Mỗi lượt có tối đa ba trường chẩn đoán chi tiết trong tệp. |
| Thứ bậc | `age`, `max_glu_serum`, `A1Cresult` | Tuổi theo khoảng 10 năm. Chỉ các mức xét nghiệm đã đo mới có thứ tự. Giá trị gốc `None` biểu thị chưa thực hiện xét nghiệm. |
| Nhị phân và trạng thái thuốc | `change`, `diabetesMed`, `insulin`, `metformin`… | Hai cột đầu là nhị phân. Với từng thuốc, mã hóa `No`, `Steady`, `Up`, `Down` như bốn trạng thái danh nghĩa. Có thể gộp ba trạng thái sau thành “có dùng”. |
| Đếm | `number_outpatient`, `number_emergency`, `number_inpatient` | Số lượt ngoại trú, cấp cứu và nội trú trong năm trước lần nhập viện đang xét. |
| Tổng kết đợt điều trị | `num_lab_procedures`, `num_procedures`, `num_medications`, `number_diagnoses`, `time_in_hospital` | Bốn biến đầu đếm xét nghiệm, thủ thuật, thuốc và chẩn đoán. Biến cuối là số ngày từ nhập viện đến xuất viện. |

### Nhãn và chất lượng dữ liệu ban đầu

Trên tệp gốc, `<30` có 11.357 lượt (11,2%), `>30` có 35.545 lượt (34,9%) và `NO` có 54.864 lượt (53,9%). Giữ nguyên mã nhãn của nguồn. `NO` có nghĩa là chưa ghi nhận lần tái nhập viện tiếp theo trong dữ liệu. Lượt điều trị ngoài hệ thống có thể bị bỏ sót. [Nghiên cứu mô tả dữ liệu của Strack và cộng sự](https://pmc.ncbi.nlm.nih.gov/articles/PMC3996476/)

Ở tệp gốc, `weight` thiếu khoảng 97%, `medical_specialty` khoảng 49% và `payer_code` khoảng 40%. Khi khám phá dữ liệu, lập bảng số lượt, số người, tỷ lệ thiếu và phân bố nhãn trước và sau từng phép lọc. Vẽ phân bố số lượt mỗi bệnh nhân và biểu đồ `time_in_hospital` theo ngày để thấy mức lặp lại và hai biên của biến đích.

---

## 3. Quy trình tiền xử lý và chuẩn bị dữ liệu

### Chọn lượt điều trị và biến đầu vào theo thời điểm

| Phân tích | Lượt đủ điều kiện | Đặc trưng được sử dụng |
| --- | --- | --- |
| Phân cụm khi nhập viện và hồi quy số ngày nằm viện | Các lượt hợp lệ của UCI, kể cả lượt kết thúc bằng tử vong hoặc chăm sóc cuối đời | Danh sách đầu vào gồm `age`, `gender`, `race`, `admission_type_id`, `admission_source_id` và ba biến tiền sử một năm. Khi dự báo, chỉ dẫn xuất thêm từ các cột này. |
| Phân lớp tại thời điểm xuất viện | Lượt có nhãn gốc hợp lệ. Loại các mã kết thúc bằng tử vong (11, 19, 20, 21) hoặc chuyển chăm sóc cuối đời (13, 14) theo `IDS_mapping.csv`. | Các biến nhập viện ở dòng trên, nhóm chẩn đoán, thông tin xét nghiệm, thuốc, các biến đếm của đợt, hình thức xuất viện và số ngày nằm viện đã biết. `readmitted` chỉ làm nhãn. |
| Khai phá bệnh đi kèm | Lượt có ít nhất một nhóm bệnh cụ thể trong ba trường chẩn đoán | Dùng chẩn đoán ghi nhận trong toàn đợt. Có thể bổ sung trạng thái thuốc trong phân tích mở rộng. |

Ở bài toán số ngày nằm viện, nhãn là `time_in_hospital`. Tổng xét nghiệm, thủ thuật, thuốc, chẩn đoán tổng kết, hình thức xuất viện và `readmitted` đều nằm ngoài đầu vào. Quy tắc này cũng áp dụng cho biến dẫn xuất, chẳng hạn số xét nghiệm mỗi ngày. Tệp công khai thiếu thời điểm ghi từng chẩn đoán, nên cả `diag_1` cũng chỉ được dùng trong phân tích sau điều trị.

### Chia tập và xử lý đặc trưng

1. Kiểm tra tính duy nhất của `encounter_id`. Giữ các lượt khác nhau của cùng một người. Tạo một bảng gán theo `patient_nbr` dùng chung cho mọi bài toán, với khoảng 80% số bệnh nhân để phát triển và 20% để kiểm thử (`GroupShuffleSplit`, `random_state=42`). Áp điều kiện lọc riêng của từng bài toán trên hai tập đã gán.
2. Trong tập phát triển, dùng 5 fold theo bệnh nhân. Dùng `StratifiedGroupKFold` cho ba lớp tái nhập viện và `GroupKFold` cho hồi quy. Kiểm tra giao các mã bệnh nhân bằng rỗng giữa các tập và giữa hai phía của từng fold. Báo cáo số lượt, số người và tỷ lệ lớp thực tế vì tỷ lệ lượt có thể khác tỷ lệ bệnh nhân. [Hướng dẫn kiểm định chéo theo nhóm](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators-for-grouped-data)
3. Đọc dấu `?` là thiếu và giữ ý nghĩa riêng của `None` ở hai trường xét nghiệm. Giữ mức “chưa biết” cho `gender` bằng `Unknown/Invalid` và chuyên khoa thiếu. Bỏ `weight` và `payer_code` khỏi mô hình chính. Với biến số cần điền khuyết, dùng trung vị của **phần học trong từng fold**, độc lập với nhãn.
4. Mã hóa one-hot biến danh nghĩa cho các mô hình dự báo, xử lý được danh mục mới khi kiểm thử. Chuẩn hóa biến số cho hồi quy tuyến tính có điều chuẩn. Tạo `prior_utilization = number_outpatient + number_emergency + number_inpatient` để thử như phương án thay thế ba biến thành phần. Chỉ học bộ biến đổi, bộ chọn đặc trưng và trọng số lớp trên phần học của fold. Giữ nguyên phân bố lớp ở các phần đánh giá.

### Quy tắc gộp chẩn đoán

Dùng phần nguyên của mã số ICD-9-CM. Gộp tuần hoàn (390–459 hoặc 785), hô hấp (460–519 hoặc 786), tiêu hóa (520–579 hoặc 787), đái tháo đường (250 và các mã con), chấn thương/ngộ độc (800–999), cơ xương (710–739), tiết niệu–sinh dục (580–629 hoặc 788), khối u (140–239) và nhóm Khác. Mã có tiền tố `V` hoặc `E` thuộc Khác. Giữ mã thiếu ở mức riêng. Bảng ánh xạ gốc dành cho chẩn đoán chính. Đồ án áp dụng cùng quy tắc cho hai trường còn lại để tạo giao dịch. [Bảng phân nhóm của Strack và cộng sự](https://pmc.ncbi.nlm.nih.gov/articles/PMC3996476/#tab2)

---

## 4. Thiết kế độ đo khoảng cách và tương tự

### Khoảng cách Gower cho hồ sơ nhập viện

Mỗi lượt nhập viện là một vectơ hỗn hợp gồm tuổi theo bậc, các biến danh nghĩa và các biến đếm tiền sử. Dùng khoảng cách Gower với trọng số bằng nhau cho các đặc trưng đã chọn.

$$d(x_i, x_j) = \frac{\sum_{k=1}^m \delta_{ij}^k d_{ij}^k(x_{ik}, x_{jk})}{\sum_{k=1}^m \delta_{ij}^k}$$

Với biến số, lấy chênh lệch tuyệt đối sau khi đưa giá trị về đoạn $[0,1]$ theo cực trị của phần học và chặn giá trị mới tại hai biên. Với biến thứ bậc có $K$ mức, chuẩn hóa hạng thành $(r-1)/(K-1)$. Với biến danh nghĩa, khoảng cách bằng 0 khi trùng mức và 1 khi khác mức. Bỏ biến hằng. Đặt $\delta_{ij}^k=0$ khi thiếu một trong hai giá trị hoặc khi một biến nhị phân bất đối xứng cùng bằng 0 ở cả hai lượt. Nếu mẫu số bằng 0, đánh dấu cặp thiếu thông tin. [Định nghĩa Gower cho dữ liệu hỗn hợp](https://stat.ethz.ch/R-manual/R-devel/library/cluster/html/daisy.html)

### Khoảng cách Jaccard cho tập chẩn đoán

Trong phần mô tả bệnh đi kèm, có thể so sánh hai lượt có tập chẩn đoán hợp lệ $A,B$ bằng Jaccard. Chỉ tính cho các lượt có ít nhất một nhóm bệnh cụ thể.

$$J(A, B) = \frac{|A \cap B|}{|A \cup B|}, \quad d_J(A, B) = 1 - J(A, B) = 1 - \frac{|A \cap B|}{|A \cup B|}$$

---

## 5. Đặc tả các bài toán khai phá

### 5.1. Phân tầng rủi ro từ hồ sơ nhập viện

Dùng K-Medoids với khoảng cách Gower. Một ma trận vuông cho 101.766 lượt cần khoảng 83 GB ở kiểu `float64`, chưa kể bộ nhớ của thuật toán. Vì vậy, thử $k=2$ đến $6$ trên các mẫu khoảng 2.000 lượt của tập phát triển. Lặp lại với ba hạt giống và gán các lượt còn lại theo từng lô vào medoid gần nhất. Tính Silhouette trên cùng một mẫu đánh giá thuộc tập phát triển, kiểm tra kích thước và độ ổn định của các cụm khi đổi mẫu. [Tài liệu K-Medoids](https://scikit-learn-extra.readthedocs.io/en/stable/generated/sklearn_extra.cluster.KMedoids.html)

Chọn $k$ theo Silhouette và độ ổn định trước khi xem kết cục. Mô tả từng cụm bằng số lượt, số bệnh nhân, nhóm tuổi, loại nhập viện và tiền sử sử dụng dịch vụ. Sau đó tính tỷ lệ `<30` trên **các lượt đủ điều kiện phân tích tái nhập viện** trong mỗi cụm, luôn ghi tử số và mẫu số. So sánh với tỷ lệ chung và kiểm tra xem thứ tự rủi ro quan sát ở tập phát triển có lặp lại trên bệnh nhân kiểm thử hay không. Nếu thứ tự thiếu ổn định, trình bày các cụm theo đặc điểm hồ sơ và kết luận chưa đủ bằng chứng để xếp tầng rủi ro.

### 5.2. Khai phá tổ hợp bệnh đi kèm

Một giao dịch là tập nhóm bệnh phân biệt lấy từ `diag_1`, `diag_2`, `diag_3` của **một lượt**. Ví dụ, `414`, `250.01`, `250.02` tạo giao dịch `{Tuần hoàn, Đái tháo đường}`. Bỏ mã thiếu và nhóm Khác khỏi giỏ bệnh vì nhóm này gộp nhiều bệnh ít liên quan. Mẫu số khi tính support là toàn bộ lượt còn ít nhất một nhóm cụ thể, kể cả giao dịch chỉ có một nhóm. Ghi số lượt bị loại vì giỏ rỗng.

Dùng FP-Growth tìm tập phổ biến và sinh luật bệnh → bệnh trên tập phát triển. Ngưỡng xuất phát là support ≥ 2%, confidence ≥ 60% và lift > 1,2. Với luật $A \Rightarrow B$, support là tỷ lệ lượt có cả $A$ và $B$, confidence là tỷ lệ có $B$ trong các lượt có $A$, còn lift bằng confidence chia cho tỷ lệ có $B$ trong tất cả giao dịch đủ điều kiện.

Chốt danh sách luật trước khi tính lại ba chỉ số trên tập kiểm thử. Với mỗi luật được trình bày, ghi cả số lượt chứa hai vế để người đọc thấy quy mô mẫu. Nếu không có luật đạt ngưỡng, báo cáo số tập phổ biến theo độ dài và chỉ ra ngưỡng nào loại các luật ứng viên. Có thể đối chiếu Apriori hoặc mở rộng sang luật bệnh → thuốc. Các luật mô tả đồng xuất hiện trong ba chẩn đoán được công bố và chỉ gợi giả thuyết để nghiên cứu tiếp.

### 5.3. Phát hiện ngoại lệ để kiểm tra dữ liệu

Dùng IQR trên tập phát triển để rà soát `num_lab_procedures / time_in_hospital`. Đánh dấu các lượt nằm ngoài khoảng $[Q_1-1{,}5\,IQR,\ Q_3+1{,}5\,IQR]$, báo cáo số lượt và minh họa vài trường hợp bằng số ngày, số xét nghiệm gốc. Giữ các giá trị hiếm nhưng hợp lệ. Chỉ loại một lượt khi xác định được lỗi dữ liệu và ghi rõ lý do.

### 5.4. Dự báo tái nhập viện khi xuất viện

Huấn luyện mô hình phân lớp ba lớp loại trừ nhau (`<30`, `>30`, `NO`). Mốc so sánh là mô hình luôn chọn lớp phổ biến nhất, với điểm số từng lớp bằng tỷ lệ của lớp đó trong phần học. So sánh cây quyết định và Random Forest trên cùng các fold. Có thể thử trọng số lớp để cải thiện phát hiện `<30`. Dùng Macro-F1 để chọn cấu hình và theo dõi riêng khả năng nhận diện lớp `<30`.

Nếu thử dùng nhãn cụm làm đặc trưng, học lại medoid trên phần học của từng fold rồi gán cụm cho phần đánh giá bằng medoid đã cố định. Báo cáo hai kết quả có và không có nhãn cụm trên cùng lượt đánh giá để đo đóng góp của phân cụm.

### 5.5. Dự báo số ngày nằm viện ngay khi nhập viện

Biến đích là `time_in_hospital`. Mốc so sánh dự báo cùng một giá trị cho mọi lượt bằng **trung vị số ngày của phần học**. So sánh hồi quy tuyến tính có điều chuẩn Ridge và Random Forest Regressor với cùng danh sách biến nhập viện ở mục 3. Chọn mô hình có MAE thấp nhất trên các fold phát triển. Chặn dự báo trong khoảng 1–14 ngày theo phạm vi của bộ dữ liệu và tính sai số trước khi làm tròn.

---

## 6. Khung đánh giá và tiêu chí nghiệm thu

Chọn mô hình và tham số bằng kiểm định chéo trong tập phát triển, ghi trung bình và độ lệch chuẩn qua năm fold cho các bài toán dự báo. Sau khi chốt, học lại trên toàn tập phát triển và đánh giá một lần trên tập kiểm thử theo bệnh nhân.

| Bài toán | Kết quả cần có trong báo cáo |
| --- | --- |
| Phân tầng | Silhouette theo $k$, độ ổn định khi đổi mẫu (Adjusted Rand Index trên cùng các lượt), bảng đặc trưng cụm và số ca `<30` trên số lượt đủ điều kiện của từng cụm ở hai tập. |
| Bệnh đi kèm | Số giao dịch, phân bố kích thước giỏ, danh sách tập phổ biến và bảng support, confidence, lift, số lượt hỗ trợ của các luật trên hai tập. |
| Ngoại lệ | Ngưỡng IQR, số lượt bị đánh dấu, ví dụ minh họa và lý do giữ hoặc loại. |
| Tái nhập viện | Macro-F1, ma trận nhầm lẫn ba lớp, precision, recall, F1 của từng lớp. Riêng với `<30`, coi hai lớp còn lại là âm, tính Average Precision từ điểm dự báo và dùng tỷ lệ `<30` làm mốc tham chiếu. |
| Số ngày nằm viện | MAE là chỉ số chính, RMSE bổ sung, cả hai tính bằng ngày. Báo cáo sai số theo thời gian nằm viện thực tế (1–3, 4–7, 8–14 ngày) và số lượt trong mỗi nhóm. |

### Tiêu chí nghiệm thu đồ án

1. **Dữ liệu có thể đối chiếu.** Bảng luồng dữ liệu ghi số lượt và số người từ tệp gốc đến từng bài toán. Có bảng ánh xạ ICD-9, danh sách biến theo thời điểm dự báo và kết quả kiểm tra số bệnh nhân trùng giữa các tập bằng 0.
2. **Kết quả có mốc so sánh.** Mỗi mô hình dự báo có kết quả trên cùng lượt với mô hình mốc. Báo cáo nêu mức chênh lệch, nhóm dễ dự báo sai và giải thích cả trường hợp mô hình phức tạp cho kết quả kém hơn.
3. **Tri thức khai phá có minh chứng.** Diễn giải một hồ sơ cụm và một luật nếu tìm được, dùng số lượt cùng tỷ lệ để minh họa. Thảo luận ảnh hưởng của người bệnh có nhiều lượt, giới hạn ba trường chẩn đoán và khả năng bỏ sót tái nhập viện ngoài hệ thống.
4. **Thực nghiệm chạy lại được.** Bàn giao notebook hoặc mã nguồn, hướng dẫn lấy dữ liệu và thứ tự chạy, phiên bản thư viện, hạt giống, cùng bảng và biểu đồ dùng trong báo cáo. Ghi rõ kết quả nào là giả thuyết rút ra từ dữ liệu lịch sử.

---

## 7. Kế hoạch triển khai và phân bổ công việc

| Thời gian | Công việc và sản phẩm trung gian |
| --- | --- |
| Ngày 1 | Kiểm tra dữ liệu UCI, ánh xạ mã, chốt cohort và danh sách biến, chia bệnh nhân, chạy hai baseline. |
| Ngày 2 | Phân lớp ba lớp: Decision Tree và Random Forest có/không có trọng số lớp, cùng 5 fold theo bệnh nhân. |
| Ngày 3 | Hồi quy LOS: Ridge và Random Forest, đánh giá MAE/RMSE, kiểm tra biến đầu vào và sai số theo nhóm ngày. |
| Ngày 4 | Gower + K-Medoids trên mẫu, thử k=2..6 và ba seed; đối chiếu biến đếm gốc với log1p. |
| Ngày 5 | FP-Growth cấp nhóm bệnh và mở rộng mã ICD-9 ba chữ số; IQR và phân tích ngoại lệ. |
| Ngày 6 | Đóng băng cấu hình, đánh giá test theo bệnh nhân, xuất bảng/biểu đồ và khoảng tin cậy. |
| Ngày 7 | Hoàn thiện báo cáo, hướng dẫn tái lập, kiểm thử và bàn giao. |

Các mốc là ngân sách tối đa trong một tuần. Pipeline thực hiện liên tục theo thứ tự phụ thuộc và có thể hoàn thành sớm hơn. Không giảm số fold, không chia ngẫu nhiên theo lượt và không dùng test để điều chỉnh mô hình nhằm rút ngắn thời gian. Ưu tiên các mô hình bắt buộc; các mở rộng khác chỉ làm khi phần chính đã hoàn thành.

Phần mở rộng luật kết hợp dùng tập mã số ICD-9 ba chữ số phân biệt của mỗi lượt, loại mã thiếu và tiền tố V/E. Mẫu số được tính riêng cho các giỏ không rỗng ở cấp này. Giữ nguyên các ngưỡng của phân tích chính, chốt luật trên development rồi đánh giá test. Không diễn giải luật đồng xuất hiện thành quan hệ nhân quả.

Phân tích độ nhạy phân cụm dùng log1p cho ba biến tiền sử trước Gower. Cấu hình biến đếm gốc vẫn là phân tích chính. Chọn k và medoid hoàn toàn bằng tiêu chí không giám sát; không chọn biến thể dựa trên mức phân tách nhãn tái nhập viện.

### Công cụ và thư viện kỹ thuật khuyến nghị

Dùng Python với `pandas`, `numpy` để xử lý dữ liệu, `scikit-learn` cho tiền xử lý, chia tập và mô hình dự báo, `mlxtend` cho FP-Growth/Apriori, `matplotlib` hoặc `seaborn` cho biểu đồ. Có thể chạy K-Medoids trên ma trận Gower của mẫu bằng `sklearn_extra.cluster.KMedoids(metric="precomputed")`. [Tài liệu triển khai K-Medoids](https://scikit-learn-extra.readthedocs.io/en/stable/generated/sklearn_extra.cluster.KMedoids.html)
