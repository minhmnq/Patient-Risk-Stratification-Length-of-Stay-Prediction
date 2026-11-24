# Đối chiếu trên cùng hồ sơ OOF

Mốc đối chiếu là CatBoost của lượt `452996191a04`, dùng dự báo ngoài fold đã lưu, không dùng model refit toàn development.

| task | candidate | pretrained_weight | folds | rows | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| readmission | tabicl_topics_ctx4096_e2 | 0.0000 | 5 | 5120 | 0.4491 | 0.0128 | 0.2512 | 0.0421 |
| readmission | tabicl_topics_ctx4096_e2 | 0.1000 | 5 | 5120 | 0.4505 | 0.0103 | 0.2512 | 0.0429 |
| readmission | tabicl_topics_ctx4096_e2 | 0.2500 | 5 | 5120 | 0.4481 | 0.0123 | 0.2489 | 0.0424 |
| readmission | tabicl_topics_ctx4096_e2 | 0.5000 | 5 | 5120 | 0.4437 | 0.0113 | 0.2457 | 0.0437 |
| readmission | tabicl_topics_ctx4096_e2 | 0.7500 | 5 | 5120 | 0.4376 | 0.0121 | 0.2340 | 0.0446 |
| readmission | tabicl_topics_ctx4096_e2 | 1.0000 | 5 | 5120 | 0.4283 | 0.0118 | 0.2213 | 0.0450 |

Trọng số 0 là CatBoost; 1 là pretrained; các giá trị giữa là phối hợp đầu ra. Đây là thăm dò sau khi xem screening trên tập con validation. Không so trực tiếp điểm trên tập con với điểm full 80 nghìn lượt, không dùng bảng này để tự động triển khai. Cần xác minh cấu hình được chọn trên đầy đủ validation.
