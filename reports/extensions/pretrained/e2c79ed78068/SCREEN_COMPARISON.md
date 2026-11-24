# Đối chiếu trên cùng hồ sơ OOF

Mốc đối chiếu là CatBoost của lượt `452996191a04`, dùng dự báo ngoài fold đã lưu, không dùng model refit toàn development.

| task | candidate | pretrained_weight | folds | rows | mae_mean | mae_std | rmse_mean | rmse_std | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| los | tabicl_ctx4096_e2 | 0.0000 | 5 | 5120 | 2.1526 | 0.0892 | 2.9612 | 0.1029 | — | — | — | — |
| los | tabicl_ctx4096_e2 | 0.1000 | 5 | 5120 | 2.1538 | 0.0891 | 2.9618 | 0.1029 | — | — | — | — |
| los | tabicl_ctx4096_e2 | 0.2500 | 5 | 5120 | 2.1566 | 0.0889 | 2.9637 | 0.1029 | — | — | — | — |
| los | tabicl_ctx4096_e2 | 0.5000 | 5 | 5120 | 2.1626 | 0.0888 | 2.9699 | 0.1029 | — | — | — | — |
| los | tabicl_ctx4096_e2 | 0.7500 | 5 | 5120 | 2.1704 | 0.0886 | 2.9799 | 0.1027 | — | — | — | — |
| los | tabicl_ctx4096_e2 | 1.0000 | 5 | 5120 | 2.1805 | 0.0880 | 2.9935 | 0.1025 | — | — | — | — |
| readmission | tabicl_ctx4096_e2 | 0.0000 | 5 | 5120 | — | — | — | — | 0.4491 | 0.0128 | 0.2512 | 0.0421 |
| readmission | tabicl_ctx4096_e2 | 0.1000 | 5 | 5120 | — | — | — | — | 0.4515 | 0.0123 | 0.2516 | 0.0427 |
| readmission | tabicl_ctx4096_e2 | 0.2500 | 5 | 5120 | — | — | — | — | 0.4496 | 0.0098 | 0.2492 | 0.0428 |
| readmission | tabicl_ctx4096_e2 | 0.5000 | 5 | 5120 | — | — | — | — | 0.4417 | 0.0051 | 0.2450 | 0.0449 |
| readmission | tabicl_ctx4096_e2 | 0.7500 | 5 | 5120 | — | — | — | — | 0.4327 | 0.0087 | 0.2319 | 0.0438 |
| readmission | tabicl_ctx4096_e2 | 1.0000 | 5 | 5120 | — | — | — | — | 0.4230 | 0.0148 | 0.2201 | 0.0460 |

Trọng số 0 là CatBoost; 1 là pretrained; các giá trị giữa là phối hợp đầu ra. Đây là thăm dò sau khi xem screening trên tập con validation. Không so trực tiếp điểm trên tập con với điểm full 80 nghìn lượt, không dùng bảng này để tự động triển khai. Cần xác minh cấu hình được chọn trên đầy đủ validation.
