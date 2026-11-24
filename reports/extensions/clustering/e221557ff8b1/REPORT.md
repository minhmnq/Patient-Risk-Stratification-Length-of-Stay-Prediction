# Độ nhạy phân cụm và bất định của tỷ lệ tái nhập viện

Extension `e221557ff8b1`, dựa trên run `fd45891cfdd2`. Các thí nghiệm bỏ biến chỉ dùng development; k=3, mẫu 2.000 và ba seed được cố định trước. Các seed và mẫu dùng cùng quy tắc với lượt đầu, biến đếm dùng log1p.

## Cấu trúc khi bỏ biến

| variant | features | k | selected_seed | silhouette_mean | silhouette_std | ari_between_seeds | minimum_cluster_fraction | ari_vs_full |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| full | 8 | 3 | 43 | 0.3366 | 0.0008 | 0.8363 | 0.2485 | 1.0000 |
| without_race | 7 | 3 | 43 | 0.3929 | 0.0132 | 0.4498 | 0.1970 | 0.8046 |
| without_race_gender | 6 | 3 | 44 | 0.4297 | 0.1643 | 0.5207 | 0.0610 | 0.4474 |
| service_history | 5 | 3 | 43 | 0.5701 | 0.0192 | 0.6919 | 0.0610 | 0.3046 |

![Độ ổn định](stability.png)

ARI giữa các seed cho biết độ ổn định khi thay mẫu và khởi tạo. ARI so với full đo mức thay đổi phân nhóm khi bỏ biến. Không so sánh Silhouette giữa các tập biến như cùng một thước đo chất lượng vì chính không gian khoảng cách đã thay đổi. Seed đại diện chọn bằng ARI, không dùng kết cục. Lượt full được đối chiếu tái lập với tìm kiếm k=3 ban đầu.

## Liên hệ giữa cụm và biến mô tả

| variant | feature | normalized_mutual_information |
| --- | --- | --- |
| full | gender | 0.5289 |
| full | race | 0.0153 |
| full | admission_type_id | 0.3244 |
| full | admission_source_id | 0.4102 |
| without_race | gender | 0.5999 |
| without_race | race | 0.0031 |
| without_race | admission_type_id | 0.2870 |
| without_race | admission_source_id | 0.3251 |
| without_race_gender | gender | 0.0002 |
| without_race_gender | race | 0.0069 |
| without_race_gender | admission_type_id | 0.5287 |
| without_race_gender | admission_source_id | 0.7362 |
| service_history | gender | 0.0002 |
| service_history | race | 0.0077 |
| service_history | admission_type_id | 0.7434 |
| service_history | admission_source_id | 0.4797 |

Normalized mutual information (NMI) đo liên hệ giữa nhãn cụm và biến, không kiểm định quan hệ nhân quả hoặc tính công bằng. Bỏ một biến khỏi đầu vào không đảm bảo mất mọi liên hệ vì các biến khác có thể tương quan với nó. Không lựa chọn biến thể theo tỷ lệ tái nhập viện.

## Khoảng tin cậy cho các cụm gốc đã cố định

| cluster | eligible_encounters | events | patients_in_cluster | risk | lower_95 | upper_95 | bootstrap_repeats_used |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 6544 | 730 | 4901 | 0.1116 | 0.1033 | 0.1198 | 500 |
| 1 | 6573 | 678 | 5484 | 0.1031 | 0.0959 | 0.1112 | 500 |
| 2 | 6571 | 731 | 4791 | 0.1112 | 0.1022 | 0.1191 | 500 |

![Tỷ lệ trên test](original_test_risks.png)

Chênh lệch từng cặp trên test, theo thứ tự cluster_a trừ cluster_b:

| cluster_a | cluster_b | risk_difference_a_minus_b | lower_95 | upper_95 | bootstrap_repeats_used |
| --- | --- | --- | --- | --- | --- |
| 0 | 1 | 0.0084 | -0.0025 | 0.0202 | 500 |
| 0 | 2 | 0.0003 | -0.0114 | 0.0121 | 500 |
| 1 | 2 | -0.0081 | -0.0187 | 0.0032 | 500 |

Lấy mẫu lại toàn bộ bệnh nhân, giữ các lượt và các cụm của người đó với cùng trọng số. Chỉ số vẫn tính theo lượt đủ điều kiện tái nhập viện. Dùng 500 lần bootstrap, khoảng percentile 95%. Đây là khoảng theo từng tỷ lệ/từng cặp, chưa hiệu chỉnh nhiều so sánh và không bao gồm bất định do học lại medoid. Không dùng việc khoảng chênh lệch chứa 0 để kết luận hai rủi ro tương đương.

Các bảng mới bổ sung bất định cho phân nhóm test đã được xem trong lượt đầu; không phải đánh giá test độc lập mới. Các biến thể bỏ biến không được áp lên test trong thực nghiệm này. Cụm có thể ổn định về cấu trúc nhưng chưa tạo phân tầng rủi ro có ích; kết luận phải dựa vào quy mô chênh lệch và bất định, không chỉ Silhouette hoặc ARI.
