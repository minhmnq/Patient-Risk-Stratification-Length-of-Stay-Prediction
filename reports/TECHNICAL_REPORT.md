# Báo cáo kỹ thuật: Phân tầng rủi ro, khai phá tổ hợp bệnh đi kèm, dự báo tái nhập viện và thời gian nằm viện từ hồ sơ bệnh án điện tử

Phân tích thực nghiệm trên bộ dữ liệu nội trú đái tháo đường tại 130 bệnh viện Hoa Kỳ (1999–2008)

---

## Tóm tắt

Báo cáo trình bày quy trình phân tích và đánh giá các bài toán khai phá dữ liệu trên 101.766 lượt điều trị nội trú của 71.518 người bệnh đái tháo đường thuộc bộ dữ liệu Diabetes 130-US Hospitals (1999–2008). Bốn bài toán được giải quyết theo đúng thời điểm phát sinh thông tin trong bệnh viện: phân cụm hồ sơ lúc tiếp nhận, dự báo thời gian nằm viện lúc tiếp nhận, dự báo khả năng tái nhập viện ba mức khi xuất viện và khai phá các cặp chẩn đoán thường xuất hiện cùng đợt. Toàn bộ dữ liệu được chia theo mã người bệnh với tỷ lệ 80/20 trước khi lọc đoàn hệ riêng cho từng bài toán, đảm bảo không có người bệnh nào xuất hiện đồng thời ở tập phát triển và tập kiểm thử.

Trên tập kiểm thử độc lập gồm 19.688 lượt đủ điều kiện tái nhập viện (sau khi loại 2.423 lượt tử vong nội viện và chăm sóc cuối đời), mô hình Random Forest có trọng số cân bằng lớp đạt Macro-F1 bằng 0,4262 (khoảng tin cậy bootstrap 95% theo người bệnh: 0,4190 đến 0,4334), cao hơn mức nền 0,2329 là 0,1933. Average Precision của lớp tái nhập dưới 30 ngày đạt 0,2092 so với tỷ lệ nền 0,1086; độ nhạy đạt 45,02% nhưng độ chính xác dự báo dương chỉ đạt 18,55%. Với bài toán dự báo thời gian nằm viện trên 20.153 lượt kiểm thử chỉ từ tám biến lúc tiếp nhận, mô hình trung vị cố định 4 ngày đạt sai số tuyệt đối trung bình (MAE) bằng 2,2542 ngày, thấp hơn Random Forest (2,2815 ngày) và hồi quy Ridge (2,2915 ngày) do hai mô hình này tối ưu sai số bình phương trên phân bố lệch phải. Ở giai đoạn mở rộng chỉ dùng kiểm định chéo năm phần trên tập phát triển, việc đổi hàm mất mát sang sai số tuyệt đối giúp MAE giảm từ 2,2610 xuống 2,2009 ngày với CatBoost và 2,2008 ngày với tổ hợp mô hình. Mức giảm này tương đương khoảng 86 phút mỗi lượt. Áp dụng khoảng dự báo Conformal phân tầng theo mức dự báo (Mondrian) nâng độ phủ thực nghiệm ở nhóm dự kiến nằm dài trên 4,1 ngày từ 63,01–67,39% lên 79,72–80,02%.

Ở nhánh không giám sát, phân cụm Gower và K-Medoids sau biến đổi $\log(1 + x)$ cho ba biến tiền sử đạt độ ổn định tốt qua các hạt giống (ARI bằng 0,8363 ở $k = 3$), nhưng tỷ lệ tái nhập dưới 30 ngày trên tập kiểm thử giữa ba cụm gần như trùng nhau (11,16%, 10,31% và 11,12%). Trong khai phá luật kết hợp bằng FP-Growth với ngưỡng support từ 2%, confidence từ 60% và lift lớn hơn 1,2, cấp nhóm bệnh rộng không có luật nào đạt yêu cầu; ở cấp mã ICD-9 ba chữ số, luật 411 kéo theo 414 được giữ vững trên tập kiểm thử với 505 lượt hỗ trợ (support 2,51%, confidence 82,11%, lift 6,88). Trên tập phát triển, việc hiệu chỉnh xác suất Platt và Isotonic cho các mô hình tái nhập viện kéo sai số hiệu chỉnh (ECE) từ 0,1807–0,1987 xuống còn 0,0005–0,0037, tạo cơ sở để phân tích ngưỡng can thiệp theo đường cong quyết định lâm sàng. Các kết quả phản ánh dữ liệu lịch sử giai đoạn 1999–2008 và không thay thế đánh giá lâm sàng hoặc kiểm định ngoại viện hiện hành.

---

## 1. Đặt vấn đề và phạm vi bài toán

Một đợt điều trị nội trú của người bệnh đái tháo đường đặt ra hai quyết định vận hành khác nhau ở hai mốc thời gian tách biệt. Khi người bệnh làm thủ tục nhập viện, bộ phận điều phối cần ước lượng sơ bộ số ngày cần giường bệnh và nhận diện nhóm hoàn cảnh tiếp nhận dựa trên thông tin hành chính cùng lịch sử khám chữa bệnh năm trước. Khi người bệnh chuẩn bị ra viện, hồ sơ đã ghi nhận thêm chẩn đoán, số lượng xét nghiệm, thủ thuật, thuốc sử dụng và nơi chuyển về sau xuất viện; câu hỏi lúc này chuyển sang khả năng người bệnh phải quay lại bệnh viện trong vòng 30 ngày.

Báo cáo tập trung trả lời bốn câu hỏi cụ thể:

1. Các lượt nhập viện có đặc điểm ban đầu tương đồng có phân tách rõ tỷ lệ tái nhập viện dưới 30 ngày hay không?
2. Những nhóm chẩn đoán hoặc mã bệnh nào thường được ghi nhận cùng nhau trong cùng một đợt điều trị?
3. Tại thời điểm xuất viện, mô hình phân lớp ba nhãn nhận diện được bao nhiêu ca tái nhập viện sớm và xác suất dự báo có đáng tin cậy để chọn ngưỡng hỗ trợ hay không?
4. Tại thời điểm nhập viện, với giới hạn đúng tám thông tin ban đầu, sai số ước lượng số ngày nằm viện ở mức nào và khoảng dự báo có đạt độ phủ đồng đều giữa các nhóm người bệnh hay không?

Nhiều thực nghiệm thứ cấp trên bộ dữ liệu công khai này mắc hai lỗi làm sai lệch kết quả đánh giá. Thứ nhất là chia ngẫu nhiên theo từng dòng lượt khám thay vì theo người bệnh, khiến các đợt nhập viện khác nhau của cùng một người nằm rải rác ở cả tập huấn luyện và tập kiểm thử. Thứ hai là đưa tổng số xét nghiệm, số thuốc hoặc chẩn đoán cuối đợt vào bài toán dự báo số ngày nằm viện lúc mới nhập viện. Toàn bộ thiết kế thực nghiệm trong báo cáo này được khóa chặt nhằm loại bỏ cả hai sai lệch đó.

---

## 2. Dữ liệu nghiên cứu và tiền xử lý

### 2.1. Nguồn dữ liệu và cấu trúc thuộc tính

Nghiên cứu sử dụng bộ dữ liệu công khai Diabetes 130-US Hospitals for Years 1999–2008 do Strack và cộng sự công bố năm 2014 từ cơ sở dữ liệu Health Facts, lưu trữ trên kho UCI Machine Learning Repository theo giấy phép CC BY 4.0. Tệp bệnh án gồm 101.766 lượt điều trị nội trú của 71.518 người bệnh và 50 cột thuộc tính, đi kèm bảng giải nghĩa các mã hình thức nhập viện, nguồn tiếp nhận và nơi chuyển về khi xuất viện.

Mọi bản ghi đều có mã lượt khám duy nhất, không có biến đếm âm và thời gian nằm viện nằm trong miền chọn mẫu gốc từ 1 đến 14 ngày. Hai cột thuốc `examide` và `citoglipton` chỉ mang một giá trị hằng duy nhất ("No") trên toàn bộ dữ liệu nên không đóng góp thông tin phân biệt cho mô hình. Hình 1 thể hiện độ lệch phải của phân bố số ngày nằm viện và hiện tượng lặp lại nhiều lượt nhập viện ở cùng một người bệnh.

![Phân bố thời gian nằm viện và tần suất nhập viện lặp lại trên bộ dữ liệu gốc](figures_report/hinh_1_phan_bo_du_lieu.png)

### 2.2. Luồng lọc đoàn hệ

Bảng dưới trình bày số lượng lượt điều trị, số người bệnh riêng biệt và phân bố nhãn tái nhập viện trước và sau khi chia tập cũng như áp dụng điều kiện lọc cho từng bài toán. Toàn bộ 71.518 người bệnh được chia 80/20 trước khi lọc. Đối với bài toán tái nhập viện, sáu mã xuất viện tương ứng với tử vong nội viện hoặc chuyển chăm sóc cuối đời (các mã 11, 13, 14, 19, 20 và 21) được loại bỏ vì không còn khả năng phát sinh tái nhập viện theo nghĩa thông thường. Phép lọc này loại 2.423 lượt, trong đó có 43 lượt mang nhãn dưới 30 ngày bất thường trong dữ liệu gốc.

| Tập dữ liệu | Bài toán áp dụng | Số lượt | Số người bệnh | Nhãn dưới 30 ngày | Nhãn sau 30 ngày | Nhãn chưa ghi nhận |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Toàn bộ dữ liệu | Số ngày nằm viện và phân cụm | 101.766 | 71.518 | 11.357 (11,16%) | 35.545 (34,93%) | 54.864 (53,91%) |
| Toàn bộ dữ liệu | Tái nhập viện (sau lọc) | 99.343 | 69.990 | 11.314 (11,39%) | 35.502 (35,74%) | 52.527 (52,87%) |
| Tập phát triển (80%) | Số ngày nằm viện và phân cụm | 81.613 | 57.214 | 9.206 (11,28%) | 28.557 (34,99%) | 43.850 (53,73%) |
| Tập phát triển (80%) | Tái nhập viện (sau lọc) | 79.655 | 56.003 | 9.175 (11,52%) | 28.521 (35,81%) | 41.959 (52,68%) |
| Tập kiểm thử (20%) | Số ngày nằm viện và phân cụm | 20.153 | 14.304 | 2.151 (10,67%) | 6.988 (34,67%) | 11.014 (54,65%) |
| Tập kiểm thử (20%) | Tái nhập viện (sau lọc) | 19.688 | 13.987 | 2.139 (10,86%) | 6.981 (35,46%) | 10.568 (53,68%) |

Giao tập mã người bệnh giữa tập phát triển và tập kiểm thử bằng 0. Tỷ lệ tái nhập dưới 30 ngày giữa hai tập chênh nhẹ (11,52% so với 10,86%) do phép chia được thực hiện theo đơn vị người bệnh, nơi một số cá nhân có số lần nhập viện cao hơn hẳn mức trung bình.

### 2.3. Dữ liệu khuyết và trạng thái không chỉ định xét nghiệm

Trong dữ liệu gốc, ký hiệu dấu hỏi (`?`) biểu thị thông tin thực sự bị khuyết khi trích xuất hồ sơ, còn chuỗi `"None"` ở hai trường glucose huyết thanh và HbA1c cho biết bác sĩ điều trị không chỉ định làm xét nghiệm đó trong đợt nằm viện. Việc không làm xét nghiệm xảy ra ở 96.420 lượt đối với glucose huyết thanh (94,75%) và 84.748 lượt đối với HbA1c (83,28%), phù hợp với nhận định ban đầu của Strack và cộng sự (2014). Hình 2 phân biệt hai loại vắng mặt dữ liệu này.

![Tỷ lệ giá trị khuyết thực sự so với xét nghiệm không được chỉ định](figures_report/hinh_2_ty_le_khuyet.png)

Cân nặng (thiếu 96,86%) và mã đối tượng thanh toán (thiếu 39,56%) được loại khỏi mô hình chính. Chuyên khoa tiếp nhận (thiếu 49,08%) và chủng tộc (thiếu 2,23%) được giữ thành một mức phân loại riêng nhằm không áp đặt giả định thiếu ngẫu nhiên hoàn toàn, vì mức độ ghi chép chuyên khoa phụ thuộc vào quy trình của từng bệnh viện trong 130 cơ sở. Ba trường chẩn đoán thiếu ít (0,02% đến 1,40%) cũng giữ mức riêng trong bài toán dự báo và được loại khỏi giỏ bệnh khi khai phá luật kết hợp.

### 2.4. Gộp mã chẩn đoán và rà soát ngoại lệ

Ba trường chẩn đoán được đọc dưới dạng chuỗi ICD-9-CM để giữ nguyên phần thập phân và tiền tố chữ, sau đó gộp thành chín nhóm theo bảng ánh xạ của Strack và cộng sự (2014): tuần hoàn (390–459, 785), hô hấp (460–519, 786), tiêu hóa (520–579, 787), đái tháo đường (250 và các mã con), chấn thương hoặc ngộ độc (800–999), cơ xương khớp (710–739), tiết niệu–sinh dục (580–629, 788), khối u (140–239) và nhóm khác (gồm tiền tố V, E và các mã còn lại). Mã thiếu được giữ tách biệt khỏi nhóm khác.

Đối với kiểm tra ngoại lệ, nhóm nghiên cứu tính tỷ số số xét nghiệm trên mỗi ngày nằm viện và xác định ngưỡng khoảng tứ phân vị (IQR) hoàn toàn trên tập phát triển: $Q_1 = 6{,}5000$, $Q_3 = 18{,}3333$, cận trên $Q_3 + 1{,}5 \times IQR = 36{,}0833$ xét nghiệm/ngày (cận dưới âm nên không có ngoại lệ phía dưới). Có 5.412 lượt phát triển và 1.340 lượt kiểm thử vượt ngưỡng trên. Các giá trị cao nhất đều thuộc những ca nằm viện đúng 1 ngày nhưng thực hiện 84 đến 111 xét nghiệm (ví dụ 111 xét nghiệm trong 1 ngày, hoặc 97 xét nghiệm trong 1 ngày). Do bệnh án gốc không đủ cơ sở phân biệt giữa lỗi nhập liệu và ca cấp cứu nặng làm dồn nhiều xét nghiệm lặp lại trong 24 giờ đầu trước khi chuyển tuyến, không có lượt điều trị nào bị tự động xóa bỏ.

---

## 3. Thiết kế thực nghiệm và khung đánh giá

### 3.1. Phân chia biến theo thời điểm ra quyết định

Tập biến đầu vào được phân tách cứng theo hai mốc nghiệp vụ. Hai mã định danh lượt khám và người bệnh luôn nằm ngoài tập đặc trưng.

| Thời điểm dự báo | Bài toán | Danh sách đặc trưng đầu vào |
| --- | --- | --- |
| Lúc tiếp nhận | Phân cụm và hồi quy số ngày nằm viện | Đúng 8 biến: độ tuổi, giới tính, chủng tộc, hình thức nhập viện, nguồn tiếp nhận, số lần khám ngoại trú, số lần cấp cứu và số lần nằm viện trong 12 tháng trước. |
| Lúc xuất viện | Phân lớp tái nhập viện ba mức | Gồm 8 biến nhập viện cộng thêm chuyên khoa, nơi chuyển về sau xuất viện, hai xét nghiệm đường huyết, trạng thái thay đổi thuốc, việc dùng thuốc đái tháo đường, 23 trạng thái thuốc riêng lẻ, 5 biến đếm tổng kết đợt (gồm cả số ngày nằm viện) và 3 nhóm chẩn đoán. |

Dữ liệu công khai không cung cấp thời điểm ghi nhận từng chẩn đoán nên ngay cả chẩn đoán chính cũng không được đưa vào mô hình lúc tiếp nhận. Những biến phát sinh trong quá trình điều trị như số xét nghiệm, số thủ thuật hay số loại thuốc đều bị loại khỏi bài toán số ngày nằm viện.

### 3.2. Kiểm định chéo và hai giai đoạn thực nghiệm

Bên trong tập phát triển, các cấu hình mô hình được đánh giá bằng kiểm định chéo 5 phần phân nhóm theo người bệnh: phân tầng theo nhãn đối với bài toán tái nhập viện và phân nhóm tiêu chuẩn đối với bài toán hồi quy. Mọi bước điền khuyết bằng trung vị, chuẩn hóa thang đo, mã hóa one-hot và hiệu chỉnh xác suất đều được học lại trên phần huấn luyện của từng phần, không sử dụng dữ liệu của phần đánh giá.

Một lưu ý phương pháp luận quan trọng là sự khác nhau giữa đơn vị chia mẫu và đơn vị chấm điểm. Việc chia tập, phân chia kiểm định chéo và lấy mẫu lại bootstrap (300 lần cho các mô hình dự báo, 500 lần cho chênh lệch cụm) đều tiến hành theo mã người bệnh để giữ nguyên sự phụ thuộc giữa nhiều lượt nhập viện của cùng một người. Trong khi đó, các chỉ số như Macro-F1, Average Precision, MAE và RMSE vẫn tính theo từng lượt điều trị vì bệnh viện phân bổ giường bệnh và lập kế hoạch theo dõi sau xuất viện cho từng đợt nằm viện riêng lẻ.

Để giữ tính khách quan của tập kiểm thử độc lập, thực nghiệm được tách thành hai giai đoạn:

1. Giai đoạn đánh giá xác nhận: gồm các mô hình cơ bản (mô hình mốc hằng số, cây quyết định, hồi quy Ridge và Random Forest), phân cụm Gower kết hợp K-Medoids và luật kết hợp FP-Growth. Toàn bộ lựa chọn mô hình, số cụm và danh sách luật đều được cố định trên tập phát triển trước khi đánh giá đúng một lần trên tập kiểm thử giữ lại.
2. Giai đoạn mở rộng trên tập phát triển: sau khi tập kiểm thử gốc đã được quan sát, mọi khảo sát bổ sung (hồi quy tối ưu sai số tuyệt đối bằng HistGradientBoosting, LightGBM, CatBoost, mô hình nền tảng dạng bảng TabPFN v2 và TabICLv2, hiệu chỉnh xác suất lồng trong fold, phân tích đường cong quyết định và khoảng dự báo Conformal phân tầng) đều chỉ được chấm trên đúng 5 phần kiểm định chéo của tập phát triển. Vì vậy, số liệu ở giai đoạn này là kết quả kiểm định chéo sau lựa chọn, chưa có một tập kiểm thử ngoại viện mới độc lập.

---

## 4. Phân cụm hồ sơ nhập viện và khai phá chẩn đoán đi kèm

### 4.1. Phân cụm Gower và K-Medoids

Hồ sơ 8 biến lúc tiếp nhận gồm cả biến danh nghĩa, biến thứ bậc (nhóm tuổi) và biến đếm lệch phải. Nghiên cứu dùng khoảng cách Gower với trọng số bằng nhau giữa các thuộc tính:

$$d(x_i, x_j) = \frac{\sum_{k=1}^m \delta_{ij}^k \, d_{ij}^k(x_{ik}, x_{jk})}{\sum_{k=1}^m \delta_{ij}^k}$$

Trong đó $d_{ij}^k$ là khoảng cách chuẩn hóa về đoạn [0, 1] trên thuộc tính thứ $k$ (chênh lệch tỷ lệ cho biến đếm, chênh lệch hạng cho biến thứ bậc, 0 hoặc 1 cho biến danh nghĩa) và $\delta_{ij}^k$ bằng 0 nếu một trong hai lượt thiếu giá trị ở thuộc tính đó. Vì ma trận khoảng cách đầy đủ cho 101.766 lượt đòi hỏi khoảng 83 GB bộ nhớ ở kiểu số thực kép, thuật toán K-Medoids (cập nhật luân phiên) được chạy trên các mẫu 2.000 lượt của tập phát triển với $k$ từ 2 đến 6 và ba hạt giống ngẫu nhiên (42, 43, 44). Silhouette được tính trên một mẫu đánh giá cố định 2.000 lượt, sau đó toàn bộ dữ liệu được gán theo lô về tâm cụm gần nhất. Cấu hình được chọn theo tiêu chí không giám sát với điều kiện ARI trung bình từ 0,50 trở lên và cụm nhỏ nhất chiếm tối thiểu 2% mẫu.

| Biến thể biến đếm tiền sử | Số cụm chọn | Silhouette (TB ± SD) | ARI giữa ba hạt giống | Tỷ lệ cụm nhỏ nhất | Đạt ngưỡng ổn định |
| --- | ---: | ---: | ---: | ---: | --- |
| Giá trị đếm gốc | 6 | 0,3608 ± 0,0400 | 0,4946 | 3,05% | Không |
| Biến đổi $\log(1 + x)$ | 3 | 0,3366 ± 0,0008 | 0,8363 | 24,85% | Có |

Ở biến thể giữ nguyên số đếm gốc, không có giá trị $k$ nào đạt ngưỡng ARI 0,50. Phép biến đổi $\log(1 + x)$ thu hẹp ảnh hưởng của các giá trị tiền sử rất lớn, giúp cấu trúc ba cụm ổn định qua các lần lấy mẫu (Hình 3).

![Hệ số Silhouette và độ ổn định ARI theo số cụm](figures_report/hinh_3_on_dinh_phan_cum.png)

Tuy nhiên, tính ổn định về mặt hình học không bảo đảm khả năng tách biệt rủi ro tái nhập viện. Bảng sau trình bày hồ sơ của ba cụm $\log(1 + x)$ trên cả hai tập dữ liệu:

| Tập dữ liệu | Cụm | Số lượt nhập viện | Lượt đủ ĐK tái nhập | Số ca dưới 30 ngày | Tỷ lệ dưới 30 ngày | Hình thức vào viện phổ biến | Nội trú năm trước (TB) |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| Phát triển | Cụm 0 | 27.608 | 26.801 | 3.116 | 11,63% | Cấp cứu (mã 1) | 0,658 |
| Phát triển | Cụm 1 | 26.679 | 26.274 | 2.826 | 10,76% | Theo lịch hẹn (mã 3) | 0,534 |
| Phát triển | Cụm 2 | 27.326 | 26.580 | 3.233 | 12,16% | Cấp cứu (mã 1) | 0,732 |
| Kiểm thử | Cụm 0 | 6.729 | 6.544 | 730 | 11,16% | Cấp cứu (mã 1) | 0,618 |
| Kiểm thử | Cụm 1 | 6.675 | 6.573 | 678 | 10,31% | Theo lịch hẹn (mã 3) | 0,523 |
| Kiểm thử | Cụm 2 | 6.749 | 6.571 | 731 | 11,12% | Cấp cứu (mã 1) | 0,687 |

Một người bệnh có thể có một lượt cấp cứu rơi vào cụm này và một lượt hẹn khám rơi vào cụm khác, do đó số người bệnh riêng của các cụm không thể cộng trực tiếp thành tổng số người bệnh. Trên tập kiểm thử, thứ tự tỷ lệ tái nhập sớm giữa cụm 0 và cụm 2 đảo nhẹ so với tập phát triển. Khi ước lượng bất định bằng 500 lần bootstrap theo người bệnh, khoảng tin cậy 95% của chênh lệch tỷ lệ tái nhập sớm từng cặp cụm là [-0,25%; +2,02%] (cụm 0 trừ cụm 1), [-1,14%; +1,21%] (cụm 0 trừ cụm 2) và [-1,87%; +0,32%] (cụm 1 trừ cụm 2). Cả ba khoảng đều chứa giá trị 0, chưa đủ bằng chứng để coi ba cụm là ba tầng rủi ro lâm sàng riêng biệt.

Phân tích độ nhạy dựa trên thông tin tương hỗ chuẩn hóa (NMI) giải thích nguồn gốc của cấu trúc cụm này: ở bộ 8 biến đầy đủ, nhãn cụm bám chặt vào giới tính (NMI 0,5289) và nguồn tiếp nhận (0,4102) hơn là chủng tộc (0,0153). Khi bỏ giới tính và chủng tộc khỏi đầu vào, sự phân nhóm chuyển mạnh sang nguồn tiếp nhận (NMI 0,7362) và hình thức nhập viện (0,5287), trong khi độ tương đồng với phân cụm gốc giảm còn ARI 0,4474. Ngoài ra, phép thử đưa nhãn cụm (học lại medoid bên trong từng fold) làm biến bổ sung cho mô hình phân lớp tái nhập viện cho kết quả trung tính trên cả 5 phần kiểm định chéo (chênh lệch Macro-F1 từng phần nằm trong khoảng -0,0016 đến +0,0041). Vì vậy, các cụm này phù hợp để mô tả hoàn cảnh hành chính lúc tiếp nhận thay vì dùng làm điểm nguy cơ.

### 4.2. Khai phá tổ hợp bệnh đi kèm

Mỗi lượt điều trị được chuyển thành một giao dịch chứa các chẩn đoán phân biệt từ ba trường chẩn đoán chính, phụ thứ nhất và phụ thứ hai. Nhóm sử dụng thuật toán FP-Growth và đối chiếu chéo với Apriori trên tập phát triển (hai thuật toán cho kết quả tập phổ biến trùng khớp hoàn toàn ở cả hai cấp độ). Bộ ngưỡng được cố định trước khi xem kiểm thử: support tối thiểu 2%, confidence tối thiểu 60% và lift lớn hơn 1,2. Mẫu số support là toàn bộ các giỏ không rỗng, giữ lại cả giỏ chỉ chứa một phần tử.

Ở cấp nhóm bệnh rộng, sau khi loại bỏ 1.786 giỏ rỗng (chỉ chứa mã thiếu hoặc nhóm khác), tập phát triển còn 79.827 giỏ (26.777 giỏ 1 nhóm, 41.569 giỏ 2 nhóm và 11.481 giỏ 3 nhóm). Có 22 tập phổ biến (8 tập đơn, 13 cặp và 1 bộ ba) và 32 luật ứng viên, nhưng không có luật nào đạt ngưỡng confidence 60% hay lift 1,2. Nhóm nghiên cứu giữ nguyên ngưỡng ban đầu, không nới lỏng sau khi nhìn kết quả.

Ở cấp mã ICD-9 ba chữ số (loại mã thiếu và tiền tố V, E), tập phát triển còn 81.578 giỏ hợp lệ (chỉ 35 giỏ rỗng; 68.980 giỏ chứa đủ 3 mã phân biệt). Từ 37 tập phổ biến và 16 luật ứng viên, duy nhất luật 411 kéo theo 414 vượt qua cả ba ngưỡng và giữ được kết quả tương đương trên 20.144 giỏ kiểm thử:

| Tập dữ liệu | Số giỏ hợp lệ | Lượt có đồng thời 411 và 414 | Support | Confidence | Lift |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phát triển | 81.578 | 2.155 | 2,64% | 83,20% | 6,81 |
| Kiểm thử | 20.144 | 505 | 2,51% | 82,11% | 6,88 |

Mã 411 đại diện cho các dạng thiếu máu cơ tim cấp và bán cấp khác, còn mã 414 là bệnh tim thiếu máu cục bộ mạn tính. Hai mã này cùng nằm trong nhóm bệnh tuần hoàn nên mối liên hệ chặt giữa chúng bị xóa nhòa khi gộp lên cấp nhóm rộng. Một phép thử bổ sung tìm luật từ chẩn đoán sang trạng thái dùng thuốc (ở ngưỡng lift lớn hơn 1,05) cũng không thu được luật nào, phản ánh mức độ phổ biến khá đồng đều của các thuốc điều trị đái tháo đường nền giữa các nhóm bệnh nội trú.

Khi mô tả đồng xuất hiện ở cấp cặp nhóm bệnh bằng hệ số tương đồng Jaccard $J(A, B) = |A \cap B| / |A \cup B|$ (không áp ngưỡng confidence), bốn cặp lớn nhất trên tập phát triển gồm tuần hoàn và đái tháo đường (14.879 lượt giao, $J = 0{,}2356$), tuần hoàn và hô hấp (12.000 lượt, $J = 0{,}2098$), đái tháo đường và hô hấp (5.834 lượt, $J = 0{,}1260$) cùng tuần hoàn và tiết niệu–sinh dục (6.555 lượt, $J = 0{,}1185$). Các luật và cặp bệnh này chỉ phản ánh việc hai chẩn đoán được ghi nhận chung trong một đợt nằm viện, không khẳng định quan hệ nhân quả hay thứ tự khởi phát.

---

## 5. Dự báo thời gian nằm viện tại thời điểm tiếp nhận

### 5.1. Kết quả kiểm thử độc lập và phân tích sai số theo độ dài thực tế

Ở giai đoạn xác nhận, tiêu chí lựa chọn chính là MAE trên 5 phần kiểm định chéo. Khi chấm trên 20.153 lượt kiểm thử giữ lại, dự báo hằng số bằng trung vị phần học (4 ngày) cho MAE thấp nhất trong ba mô hình bắt buộc:

| Mô hình (kiểm thử độc lập, 20.153 lượt) | Được chọn qua CV | MAE (ngày) | RMSE (ngày) |
| --- | --- | ---: | ---: |
| Dự báo trung vị cố định (4 ngày) | Có | 2,2542 | 2,9933 |
| Random Forest (tối ưu bình phương sai số) | Không | 2,2815 | 2,9125 |
| Hồi quy Ridge (alpha = 1, tối ưu bình phương sai số) | Không | 2,2915 | 2,9220 |

Hình 4 chỉ rõ nguyên nhân qua sai số từng nhóm độ dài thực tế. Trên nhóm 1–3 ngày (9.772 lượt, chiếm 48,5% tập kiểm thử), Random Forest và Ridge cho MAE cao hơn dự báo 4 ngày khoảng 0,29 đến 0,31 ngày; trong khi trên nhóm 8–14 ngày (3.069 lượt), sai số vẫn ở mức rất cao từ 5,36 đến 5,98 ngày.

![Sai số tuyệt đối trung bình theo nhóm độ dài nằm viện thực tế trên tập kiểm thử](figures_report/hinh_4_sai_so_los_nhom.png)

Chênh lệch giữa hai thước đo xuất phát từ tính chất của hàm mục tiêu. Phân bố số ngày nằm viện lệch phải mạnh nên kỳ vọng có điều kiện cao hơn trung vị. Hai mô hình ban đầu học theo sai số bình phương ($L_2$) nên kéo dự báo về phía kỳ vọng, giúp cải thiện RMSE nhưng làm tăng độ lệch tuyệt đối trên nhóm bệnh nhân xuất viện sớm vốn chiếm gần một nửa đoàn hệ. Bên cạnh đó, tám biến hành chính lúc làm thủ tục nhập viện thiếu hoàn toàn thông tin mức độ nặng lâm sàng để phân biệt các đợt nằm viện kéo dài quá một tuần.

### 5.2. Mở rộng với hàm mất mát sai số tuyệt đối trên tập phát triển

Giữ nguyên tám biến nhập viện và đúng 5 phần kiểm định chéo (81.613 lượt phát triển), nhóm nghiên cứu chuyển hàm mục tiêu sang sai số tuyệt đối ($L_1$) và đối chiếu nhiều họ mô hình từ cây tăng cường gradient tới mô hình nền tảng dạng bảng (Bảng dưới trình bày trung bình qua 5 phần):

| Mô hình (5 phần kiểm định chéo, 81.613 lượt) | MAE trung bình (ngày) | Độ lệch chuẩn MAE | RMSE trung bình (ngày) | Giảm MAE so với mốc 4 ngày |
| --- | ---: | ---: | ---: | ---: |
| Tổ hợp lồng (CatBoost, LightGBM) | 2,2008 | 0,0100 | 3,0214 | 0,0602 |
| CatBoost (độ sâu 5, tối ưu MAE) | 2,2009 | 0,0100 | 3,0200 | 0,0601 |
| LightGBM (1.000 cây, tối ưu L1) | 2,2032 | 0,0108 | 3,0283 | 0,0578 |
| CatBoost dự báo phân vị (MultiQuantile) | 2,2042 | 0,0118 | 3,0336 | 0,0568 |
| TabICLv2 (ngữ cảnh 65.290 lượt, trung vị) | 2,2082 | 0,0101 | 3,0162 | 0,0528 |
| HistGradientBoosting (15 lá, tối ưu L1) | 2,2123 | 0,0113 | 3,0607 | 0,0487 |
| TabPFN v2 (ngữ cảnh 10.000 lượt, trung vị) | 2,2295 | 0,0205 | 3,0131 | 0,0315 |
| Trung vị cố định (4 ngày) | 2,2610 | 0,0125 | 3,0156 | 0,0000 |

CatBoost và tổ hợp lồng đều vượt mốc trung vị trên cả 5 phần kiểm định chéo, tuy nhiên mức cải thiện tuyệt đối chỉ khoảng 0,060 ngày (tương đương gần 86 phút). Đồng thời, RMSE của các mô hình tối ưu $L_1$ đều cao hơn nhẹ so với mức 3,0156 của dự báo hằng số. Khoảng cách sát nhau giữa các họ mô hình hiện đại (từ 2,2008 đến 2,2123 ngày) cho thấy nút thắt chủ yếu nằm ở lượng thông tin chứa trong tám biến lúc nhập viện chứ không nằm ở độ phức tạp của thuật toán.

### 5.3. Khoảng dự báo 80% và hiệu chỉnh phân tầng Mondrian

Vì sai số dự báo điểm vượt quá 2,2 ngày, việc cung cấp kèm khoảng dự báo có kiểm soát độ phủ trở nên cần thiết hơn một con số đơn lẻ. Nhóm áp dụng dự báo bảo toàn (Conformal Prediction) ở mức danh nghĩa 80% lồng trong 5 phần kiểm định chéo. Khi dùng một cặp phân vị dư số chung cho toàn tập, độ phủ tổng thể đạt xấp xỉ 80–83%, nhưng nhóm bệnh nhân thực tế nằm dài 8–14 ngày chỉ đạt độ phủ 33,0–36,0%. Ngay cả khi chia theo chính mức dự báo sẵn có lúc nhập viện, những ca được mô hình dự báo trên 4,1 ngày vẫn bị hụt phủ xuống 63,01% (HistGradientBoosting), 64,76% (LightGBM) và 67,39% (CatBoost).

Việc tách riêng ngưỡng dư số Conformal theo ba tầng giá trị dự báo (dưới 3,3 ngày; từ 3,3 đến 4,1 ngày; trên 4,1 ngày) theo phương pháp Mondrian khắc phục trực tiếp độ lệch có điều kiện này mà không dùng bất kỳ biến hậu nhập viện nào (Hình 5 và bảng dưới).

![Độ phủ khoảng dự báo 80% trước và sau phân tầng Mondrian ở nhóm dự kiến nằm dài](figures_report/hinh_5_do_phu_mondrian.png)

| Mô hình | Cách ước lượng khoảng 80% | Độ phủ toàn tập | Tầng dưới 3,3 ngày | Tầng 3,3–4,1 ngày | Tầng trên 4,1 ngày (độ rộng TB) |
| --- | --- | ---: | ---: | ---: | ---: |
| HistGradientBoosting (L1) | Ngưỡng chung toàn tập | 82,33% | 90,18% | 77,97% | 63,01% (7,00 ngày) |
| HistGradientBoosting (L1) | Phân tầng Mondrian | 84,31% | 90,18% | 80,83% | 79,72% (9,72 ngày) |
| CatBoost (sâu 5, MAE) | Ngưỡng chung toàn tập | 79,97% | 88,74% | 77,51% | 67,39% (7,18 ngày) |
| CatBoost (sâu 5, MAE) | Phân tầng Mondrian | 79,99% | 79,96% | 80,01% | 79,99% (8,82 ngày) |
| LightGBM (1.000 cây, L1) | Ngưỡng chung toàn tập | 80,01% | 88,53% | 77,61% | 64,76% (7,12 ngày) |
| LightGBM (1.000 cây, L1) | Phân tầng Mondrian | 80,07% | 80,17% | 80,03% | 79,94% (8,67 ngày) |
| TabICLv2 (65k ngữ cảnh) | Ngưỡng chung (CQR) | 80,02% | 83,40% | 77,72% | 81,07% (8,30 ngày) |
| TabICLv2 (65k ngữ cảnh) | Phân tầng Mondrian (CQR) | 80,04% | 80,02% | 80,05% | 80,02% (7,98 ngày) |

Đối với các ca bệnh bất ngờ kéo dài từ 8 đến 14 ngày dù hồ sơ ban đầu ở mức bình thường, độ phủ thực nghiệm vẫn dừng ở 33,1% đến 41,5%. Đây là giới hạn không thể gỡ bỏ nếu chưa bổ sung dữ liệu lâm sàng phát sinh khi tiếp nhận cấp cứu.

---

## 6. Dự báo tái nhập viện khi xuất viện và phân tích giá trị ứng dụng

### 6.1. Kết quả kiểm thử độc lập và đối chứng biểu diễn

Trên 19.688 lượt kiểm thử giữ lại (tỷ lệ tái nhập dưới 30 ngày là 10,86%), mô hình Random Forest cân bằng lớp được chọn qua kiểm định chéo đạt Macro-F1 bằng 0,4262 (khoảng tin cậy bootstrap 95%: 0,4190 đến 0,4334), vượt mô hình mốc luôn dự báo lớp phổ biến nhất (0,2329) một khoảng 0,1933 (khoảng tin cậy chênh lệch: 0,1856 đến 0,2012). Average Precision của lớp dưới 30 ngày đạt 0,2092 (khoảng tin cậy: 0,1911 đến 0,2287).

| Lớp nhãn | Precision | Recall | F1-score | Số lượt thực tế |
| --- | ---: | ---: | ---: | ---: |
| Dưới 30 ngày (<30) | 0,1855 | 0,4502 | 0,2628 | 2.139 |
| Sau 30 ngày (>30) | 0,4614 | 0,3348 | 0,3880 | 6.981 |
| Chưa ghi nhận (NO) | 0,6655 | 0,5941 | 0,6278 | 10.568 |

Hình 6 cho thấy sự đánh đổi điển hình khi áp dụng trọng số cân bằng lớp: mô hình bắt trúng 963 trên 2.139 ca tái nhập sớm (45,02%), nhưng đồng thời gắn nhãn nhầm 2.127 lượt tái nhập muộn và 2.100 lượt chưa ghi nhận sang nhóm dưới 30 ngày. Vì khoảng 81,4% cảnh báo dương của nhãn cứng là dương tính giả, không nên dùng trực tiếp nhãn phân lớp làm điều kiện tự động triển khai các can thiệp tốn kém.

![Ma trận nhầm lẫn ba lớp tái nhập viện trên tập kiểm thử độc lập](figures_report/hinh_6_ma_tran_nham_lan.png)

Các phép đối chứng trên đúng 5 phần kiểm định chéo tập phát triển xác nhận hai quyết định thiết kế. Thứ nhất, dùng trọng số cân bằng lớp tăng Macro-F1 của cây quyết định từ 0,3855 lên 0,4204 (mức tăng 0,0348). Thứ hai, giữ tách riêng ba biến tiền sử ngoại trú, cấp cứu và nội trú cho kết quả tốt hơn việc cộng dồn thành một tổng chung trên cả cây quyết định (Macro-F1 0,4204 so với 0,4091; AP 0,2038 so với 0,1900) lẫn hồi quy Ridge dự báo ngày nằm viện (MAE 2,3005 so với 2,3073 ngày).

### 6.2. Mở rộng trên tập phát triển: cây tăng cường và mô hình nền tảng dạng bảng

Bảng sau so sánh 10 cấu hình trên toàn bộ 79.655 lượt kiểm định chéo theo người bệnh của tập phát triển (giá trị Macro-F1 và AP là trung bình qua 5 phần; Recall và Precision tính gộp trên dự báo ngoài mẫu):

| Mô hình (5 phần kiểm định chéo, 79.655 lượt) | Macro-F1 (TB ± SD) | AP lớp <30 | Recall lớp <30 | Precision lớp <30 |
| --- | ---: | ---: | ---: | ---: |
| Tổ hợp lồng (40% CatBoost GPU + 60% TabICLv2) | 0,4647 ± 0,0064 | 0,2373 | 0,3138 | 0,2451 |
| TabICLv2 (63,7k ngữ cảnh, điều chỉnh prior) | 0,4637 ± 0,0050 | 0,2308 | 0,2590 | 0,2570 |
| TabICLv2 kết hợp mã hóa chuyên khoa (điều chỉnh prior) | 0,4589 ± 0,0062 | 0,2263 | 0,2649 | 0,2428 |
| CatBoost GPU (độ sâu 7, 1.200 cây) | 0,4540 ± 0,0035 | 0,2370 | 0,3992 | 0,2157 |
| LightGBM (1.000 cây, cân bằng lớp) | 0,4521 ± 0,0060 | 0,2284 | 0,3683 | 0,2135 |
| CatBoost CPU (độ sâu 7, 600 cây) | 0,4505 ± 0,0055 | 0,2350 | 0,4133 | 0,2130 |
| Random Forest cân bằng lớp | 0,4334 ± 0,0060 | 0,2181 | 0,4578 | 0,1965 |
| TabICLv2 nguyên bản (chưa điều chỉnh prior) | 0,3971 ± 0,0039 | 0,2301 | 0,0196 | 0,5405 |
| TabPFN v2 (ngữ cảnh 5.000 lượt, điều chỉnh prior) | 0,3864 ± 0,0302 | 0,1849 | 0,1830 | 0,1380 |
| Mô hình mốc theo tỷ lệ nền | 0,2300 ± 0,0000 | 0,1152 | 0,0000 | 0,0000 |

Điểm đáng lưu ý nằm ở tác động của mất cân bằng lớp lên mô hình nền tảng dạng bảng. Dù TabICLv2 nguyên bản có khả năng xếp hạng tốt (AP bằng 0,2301), việc ra quyết định theo xác suất lớn nhất chỉ bắt được 1,96% ca tái nhập sớm (Macro-F1 bằng 0,3971). Sau khi điều chỉnh tỷ lệ tiên nghiệm theo log-odds trên phần huấn luyện của từng fold, Macro-F1 tăng lên 0,4637. Phối hợp tuyến tính giữa CatBoost GPU và TabICLv2 cho kết quả cân bằng tốt nhất (Macro-F1 bằng 0,4647, AP bằng 0,2373), trong khi TabPFN v2 bị giới hạn ngữ cảnh ở mức 5.000 lượt để vừa bộ nhớ đồ họa 16 GB ở không gian 41 đặc trưng nên đạt hiệu quả thấp hơn rõ rệt.

Về mặt chi phí tính toán, cấu hình suy luận BF16 kết hợp cơ chế bộ nhớ đệm biểu diễn hàng cho TabICLv2 trên GPU 16 GB (RTX 5080) giúp giảm thời gian suy luận ở phép đo 12.000 lượt ngữ cảnh từ 5,338 giây xuống 0,500 giây (nhanh gấp 10,68 lần) và hạ đỉnh bộ nhớ đồ họa từ 11.930,1 MiB xuống 494,1 MiB, với sai khác xác suất trung bình so với độ chính xác đơn FP32 chỉ bằng 0,00156.

### 6.3. Hiệu chỉnh xác suất và đường cong quyết định lâm sàng

Các mô hình dùng trọng số cân bằng lớp có xu hướng đẩy điểm số của lớp dưới 30 ngày lên cao hơn nhiều so với tỷ lệ xảy ra thực tế. Trên 79.655 lượt kiểm định chéo, sai số hiệu chỉnh (ECE chia 10 khoảng) của Random Forest thô là 0,1987 (Brier 0,1375), còn CatBoost là 0,1807 đến 0,1872 (tệ hơn mức Brier 0,1019 của mô hình mốc hằng số). Nếu trình bày trực tiếp điểm thô dưới dạng phần trăm rủi ro, nhân viên y tế sẽ đánh giá sai mức độ nguy hiểm của ca bệnh.

| Mô hình | Hiệu chỉnh xác suất | AP lớp <30 | Brier | ECE (10 khoảng) | Precision ở Top 5% | Lift ở Top 5% | Recall ở Top 20% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Random Forest cân bằng lớp | Điểm thô | 0,2171 | 0,1375 | 0,1987 | 30,33% | 2,63 lần | 37,67% |
| Random Forest cân bằng lớp | Platt (lồng trong fold) | 0,2169 | 0,0976 | 0,0023 | 29,93% | 2,60 lần | 37,62% |
| CatBoost CPU (600 cây) | Điểm thô | 0,2342 | 0,1343 | 0,1872 | 33,49% | 2,91 lần | 39,39% |
| CatBoost CPU (600 cây) | Platt (lồng trong fold) | 0,2340 | 0,0967 | 0,0033 | 33,74% | 2,93 lần | 39,39% |
| CatBoost GPU (1.200 cây) | Điểm thô | 0,2363 | 0,1324 | 0,1807 | 34,12% | 2,96 lần | 39,08% |
| CatBoost GPU (1.200 cây) | Isotonic (lồng trong fold) | 0,2316 | 0,0967 | 0,0005 | 33,99% | 2,95 lần | 39,13% |
| TabICLv2 (63,7k ngữ cảnh) | Isotonic (lồng trong fold) | 0,2262 | 0,0970 | 0,0010 | 32,51% | 2,82 lần | 38,68% |

Hồi quy Platt giữ gần như nguyên vẹn khả năng xếp hạng (AP chỉ lệch 0,0002 đến 0,0003) đồng thời hạ ECE xuống dưới 0,0037. Hồi quy Isotonic hạ ECE sâu hơn (0,0005) nhưng làm AP giảm nhẹ khoảng 0,004 đến 0,005 do dạng hàm bậc thang. Với xác suất đã hiệu chỉnh, nhóm 5% người bệnh điểm cao nhất của CatBoost có tỷ lệ tái nhập thực tế khoảng 34%, cao gấp gần 3 lần mức trung bình bệnh viện.

Khi sử dụng mô hình để phân bổ nhân lực gọi điện chăm sóc sớm sau xuất viện, bệnh viện cần chọn một ngưỡng xác suất phù hợp với năng lực thực tế. Phân tích đường cong quyết định (Vickers và Elkin, 2006) trên dải ngưỡng từ 5% đến 35% (Hình 7) cho thấy mô hình luôn đem lại lợi ích ròng cao hơn cả hai chiến lược mặc định (can thiệp toàn viện và không can thiệp). Cụ thể tại ngưỡng 15%, phương án can thiệp đại trà toàn bộ người bệnh xuất viện có lợi ích ròng âm (-0,0410), trong khi lọc theo CatBoost (hiệu chỉnh Platt) đạt lợi ích ròng dương +0,0179: bệnh viện chỉ cần theo dõi 20,61% tổng số ca xuất viện nhưng phát hiện được 40,07% ca tái nhập sớm (tỷ lệ cảnh báo đúng 22,39%, cao gấp 1,94 lần chọn ngẫu nhiên), giúp tránh được khoảng 33,4 lượt can thiệp không cần thiết trên mỗi 100 ca xuất viện ở cùng mức lợi ích ròng.

![Đường cong quyết định lâm sàng và đánh đổi vận hành theo ngưỡng xác suất](figures_report/hinh_7_duong_cong_quyet_dinh.png)

### 6.4. Yếu tố ảnh hưởng và độ ổn định trên các phân nhóm

Kết quả giải thích độc lập trên hai họ mô hình đều hội tụ vào cùng một nhóm biến chi phối. Theo hoán vị đặc trưng trên Random Forest (tính trên mẫu 4.000 lượt validation của tập phát triển, lặp 3 lần), biến làm giảm Macro-F1 mạnh nhất là số lượt điều trị nội trú năm trước (0,0336 ± 0,0038), tiếp theo là hình thức xuất viện (0,0138 ± 0,0046), số lượt khám ngoại trú (0,0066) và số lượt cấp cứu (0,0064). Trên CatBoost theo giá trị SHAP (Hình 8), hai đặc trưng dẫn đầu vẫn là số lượt nội trú năm trước (0,1845) và việc xuất viện về nhà tự theo dõi (0,1138), theo sau là tổng số chẩn đoán (0,0425), nhóm tuổi (0,0382) và số loại thuốc trong đợt (0,0336). Phần lớn các thuốc tiểu đường ít gặp có đóng góp gần bằng 0.

![Mức độ ảnh hưởng trung bình của 12 đặc trưng đứng đầu theo giá trị SHAP](figures_report/hinh_8_muc_do_anh_huong_shap.png)

Quan sát ba ca bệnh minh họa trên tập kiểm định chéo làm rõ hành vi dự báo của mô hình. Ở trường hợp dương tính thật (điểm thô 0,7765, nhãn dưới 30 ngày), đóng góp tăng nguy cơ tập trung vào lịch sử nội trú (+0,8958) và cấp cứu (+0,3313). Ở trường hợp dương tính giả (điểm thô 0,7415, nhãn thực tế sau 30 ngày), người bệnh vẫn là ca bệnh mạn tính phải nhập viện lại nhưng sau mốc 30 ngày; với lịch sử nội trú dày (+0,9561), mô hình khó phân biệt khoảng cách thời gian chỉ vài tuần quanh ngưỡng cắt 30 ngày. Ở trường hợp âm tính giả (điểm thô 0,0891, nhãn dưới 30 ngày), người bệnh chưa từng nằm viện năm trước (-0,1832), ít chẩn đoán và trẻ tuổi hơn, thuộc dạng biến cố cấp tính không thể hiện qua tiền sử hành chính.

Bảng dưới kiểm tra độ ổn định và sai số hiệu chỉnh của tổ hợp CatBoost và TabICLv2 trên 14 phân nhóm nhân khẩu học và tiền sử nội trú (cùng 15 phân nhóm đầy đủ khi tính cả nhóm chủng tộc khác):

| Trục phân nhóm | Phân nhóm | Số lượt | Tỷ lệ <30 thực tế | Macro-F1 | AP lớp <30 | Recall <30 | Brier hiệu chỉnh | ECE hiệu chỉnh |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Độ tuổi | 0–39 | 5.001 | 11,48% | 0,5094 | 0,3511 | 47,21% | 0,0882 | 0,0121 |
| Độ tuổi | 40–59 | 21.316 | 10,05% | 0,4845 | 0,2445 | 29,79% | 0,0844 | 0,0064 |
| Độ tuổi | 60–79 | 37.972 | 11,93% | 0,4523 | 0,2276 | 30,51% | 0,1004 | 0,0037 |
| Độ tuổi | 80–99 | 15.366 | 12,55% | 0,4409 | 0,2057 | 30,48% | 0,1067 | 0,0057 |
| Giới tính | Nữ | 42.824 | 11,62% | 0,4684 | 0,2428 | 32,01% | 0,0970 | 0,0035 |
| Giới tính | Nam | 36.830 | 11,40% | 0,4594 | 0,2290 | 30,63% | 0,0960 | 0,0027 |
| Chủng tộc | Da trắng | 59.496 | 11,66% | 0,4648 | 0,2425 | 31,59% | 0,0974 | 0,0026 |
| Chủng tộc | Gốc Phi | 15.002 | 11,51% | 0,4563 | 0,2174 | 31,23% | 0,0976 | 0,0086 |
| Chủng tộc | Gốc Mỹ Latinh | 1.629 | 11,11% | 0,4789 | 0,2930 | 37,02% | 0,0903 | 0,0102 |
| Chủng tộc | Châu Á | 509 | 9,04% | 0,4696 | 0,2888 | 36,96% | 0,0754 | 0,0174 |
| Chủng tộc | Chưa ghi nhận | 1.831 | 9,12% | 0,4331 | 0,1976 | 19,16% | 0,0793 | 0,0050 |
| Nội trú năm trước | 0 lần | 52.993 | 8,67% | 0,4276 | 0,1663 | 14,06% | 0,0768 | 0,0014 |
| Nội trú năm trước | 1 lần | 15.251 | 13,32% | 0,3861 | 0,2086 | 24,91% | 0,1127 | 0,0042 |
| Nội trú năm trước | Từ 2 lần trở lên | 11.411 | 22,34% | 0,3133 | 0,3399 | 67,75% | 0,1666 | 0,0160 |

Sai số hiệu chỉnh được giữ dưới 1% trên đa số các nhóm lớn. Tuy vậy, cần chú ý hai chênh lệch khi diễn giải: khả năng phân biệt ở nhóm người bệnh gốc Phi thấp hơn nhóm da trắng khoảng 0,025 (AP 0,2174 so với 0,2425) dù tỷ lệ tái nhập thực tế gần như nhau; và ECE tăng lên 0,0174 ở nhóm mẫu nhỏ (người châu Á, 509 lượt) cũng như 0,0160 ở nhóm đã từng nằm viện từ 2 lần trở lên. Chưa có khoảng tin cậy riêng hay điều chỉnh yếu tố gây nhiễu theo từng phân nhóm nên các số liệu này đóng vai trò theo dõi rủi ro sai lệch hơn là kết luận nhân quả về tính công bằng.

---

## 7. Thảo luận, giới hạn nghiên cứu và kết luận

Các thực nghiệm trình bày trong báo cáo cho thấy kết quả phụ thuộc chặt chẽ vào thiết kế ranh giới thời điểm, hàm mục tiêu và chất lượng dữ liệu gốc. Nếu chỉ dùng tám biến hành chính tại thời điểm làm thủ tục nhập viện, các thuật toán hiện đại nhất cũng chỉ giảm sai số dự báo ngày nằm viện khoảng 86 phút so với mức trung vị 4 ngày. Ở bài toán tái nhập viện khi xuất viện, mô hình tách biệt được nhóm nguy cơ cao tương đối rõ (top 5% có tỷ lệ tái nhập gấp gần 3 lần trung bình), song phần giá trị thực tiễn phụ thuộc vào việc hiệu chỉnh xác suất và đặt ngưỡng sàng lọc phù hợp với nhân lực theo dõi sau xuất viện. Ngược lại, phân cụm không giám sát và luật kết hợp cấp nhóm bệnh mang lại bằng chứng mô tả hơn là công cụ phân tầng rủi ro lâm sàng.

Năm giới hạn chính cần được giữ nguyên khi đọc và sử dụng kết quả:

1. Độ trôi thời gian và hệ mã: dữ liệu được thu thập giai đoạn 1999–2008 tại Hoa Kỳ, sử dụng hệ mã ICD-9-CM (đã chuyển sang ICD-10-CM từ năm 2015) và chưa ghi nhận các nhóm thuốc điều trị đái tháo đường phổ biến hiện nay như ức chế SGLT2 hay đồng vận GLP-1. Tỷ lệ nền và trọng số mô hình không thể áp dụng trực tiếp sang bệnh viện đương thời nếu không hiệu chỉnh lại.
2. Mất dấu tái nhập viện ngoài hệ thống: nhãn "chưa ghi nhận" chỉ cho biết không tìm thấy đợt nhập viện kế tiếp trong phạm vi dữ liệu ghi nhận. Các trường hợp tái nhập tại bệnh viện khác hoặc tử vong sau khi về nhà đều có thể rơi vào nhóm này.
3. Giới hạn miền chọn mẫu 1–14 ngày: mọi đợt điều trị kéo dài quá hai tuần đã bị loại ngay từ bộ dữ liệu gốc, do đó dự báo điểm và khoảng Conformal 80% không được ngoại suy sang các ca hồi sức tích cực hoặc nằm viện dài ngày.
4. Thiếu thông tin lâm sàng động: bộ dữ liệu thiếu dấu hiệu sinh tồn, diễn tiến xét nghiệm theo ngày, thời điểm ghi nhận từng chẩn đoán và các yếu tố xã hội học (người chăm sóc tại nhà, khả năng tiếp cận thuốc sau xuất viện). Đây là nguyên nhân chính khiến sai số ở nhóm nằm dài 8–14 ngày vẫn lớn và tỷ lệ dương tính giả ở dự báo tái nhập sớm còn cao.
5. Giới hạn suy diễn nhân quả và kiểm định ngoại viện: mọi đóng góp đặc trưng (như chỉ số SHAP hoặc hoán vị biến) và luật đồng xuất hiện 411 kéo theo 414 chỉ biểu thị liên hệ thống kê quan sát được, không chứng minh tác động nhân quả để thay đổi phác đồ điều trị. Đồng thời, các kết quả mở rộng trên tập phát triển chưa có một đoàn hệ kiểm thử độc lập mới.

Đối với ứng dụng thử nghiệm trên dữ liệu nội trú thực tế, hai hướng cải thiện trực tiếp nhất là bổ sung nhóm chỉ số sinh hiệu và xét nghiệm cấp cứu ban đầu cho bài toán số ngày nằm viện, và thực hiện hiệu chỉnh lại xác suất kèm theo dõi định kỳ sai số hiệu chỉnh theo nhóm tuổi và chủng tộc trên hệ mã ICD-10-CM hiện hành. Ở quy mô dữ liệu và tài nguyên hiện tại, một cấu hình gọn nhẹ như CatBoost kết hợp hiệu chỉnh xác suất Platt, khoảng dự báo Mondrian 80% và thanh trượt ngưỡng can thiệp theo đường cong quyết định đáp ứng tốt yêu cầu minh bạch, dễ diễn giải và an toàn về mặt phương pháp khi trình diễn nghiên cứu.

---

## Tài liệu tham khảo

1. Strack, B., DeShazo, J. P., Gennings, C., Olmo, J. L., Ventura, S., Cios, K. J., & Clore, J. N. (2014). Impact of HbA1c measurement on hospital readmission rates: Analysis of 70,000 clinical database patient records. *BioMed Research International*, 2014, 781670. https://pmc.ncbi.nlm.nih.gov/articles/PMC3996476/
2. UCI Machine Learning Repository. *Diabetes 130-US Hospitals for Years 1999–2008*. doi:10.24432/C5230J (giấy phép CC BY 4.0).
3. Collins, G. S., Moons, K. G. M., Dhiman, P., et al. (2024). TRIPOD+AI statement: updated guidance for reporting clinical prediction models that use regression or machine learning methods. *BMJ*, 385, e078378. https://www.bmj.com/content/385/bmj-2023-078378
4. Gower, J. C. (1971). A general coefficient of similarity and some of its properties. *Biometrics*, 27(4), 857–871.
5. Vickers, A. J., & Elkin, E. B. (2006). Decision curve analysis: a novel method for evaluating prediction models. *Medical Decision Making*, 26(6), 565–574.
6. Vovk, V., Gammerman, A., & Shafer, G. (2005). *Algorithmic Learning in a Random World*. Springer.
7. Romano, Y., Patterson, E., & Candès, E. J. (2019). Conformalized quantile regression. *Advances in Neural Information Processing Systems*, 32.
8. Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., & Gulin, A. (2018). CatBoost: unbiased boosting with categorical features. *Advances in Neural Information Processing Systems*, 31.
9. Lundberg, S. M., Erion, G., Chen, H., et al. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, 2(1), 56–67.
10. Hollmann, N., Müller, S., Purucker, L., et al. (2025). Accurate predictions on small data with a tabular foundation model. *Nature*, 637, 319–326.
11. Qu, J., Holzmüller, D., Varoquaux, G., & Le Morvan, M. (2025). TabICL: A Tabular Foundation Model for In-Context Learning on Large Data. *arXiv:2502.05564*.
