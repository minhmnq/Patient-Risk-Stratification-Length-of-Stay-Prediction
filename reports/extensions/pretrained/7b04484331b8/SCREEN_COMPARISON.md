# Đối chiếu trên cùng hồ sơ OOF

Mốc đối chiếu là CatBoost của lượt `452996191a04`, dùng dự báo ngoài fold đã lưu, không dùng model refit toàn development.

| task | candidate | pretrained_weight | folds | rows | mae_mean | mae_std | rmse_mean | rmse_std | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| los | tabicl_ctx8192_e1 | 0.0000 | 5 | 5120 | 2.1526 | 0.0892 | 2.9612 | 0.1029 | — | — | — | — |
| los | tabicl_ctx8192_e1 | 0.1000 | 5 | 5120 | 2.1531 | 0.0883 | 2.9603 | 0.1025 | — | — | — | — |
| los | tabicl_ctx8192_e1 | 0.2500 | 5 | 5120 | 2.1545 | 0.0870 | 2.9596 | 0.1018 | — | — | — | — |
| los | tabicl_ctx8192_e1 | 0.5000 | 5 | 5120 | 2.1579 | 0.0852 | 2.9604 | 0.1008 | — | — | — | — |
| los | tabicl_ctx8192_e1 | 0.7500 | 5 | 5120 | 2.1624 | 0.0834 | 2.9636 | 0.1000 | — | — | — | — |
| los | tabicl_ctx8192_e1 | 1.0000 | 5 | 5120 | 2.1681 | 0.0818 | 2.9691 | 0.0992 | — | — | — | — |
| readmission | tabicl_ctx8192_e1 | 0.0000 | 5 | 5120 | — | — | — | — | 0.4491 | 0.0128 | 0.2512 | 0.0421 |
| readmission | tabicl_ctx8192_e1 | 0.1000 | 5 | 5120 | — | — | — | — | 0.4528 | 0.0163 | 0.2509 | 0.0418 |
| readmission | tabicl_ctx8192_e1 | 0.2500 | 5 | 5120 | — | — | — | — | 0.4526 | 0.0123 | 0.2481 | 0.0410 |
| readmission | tabicl_ctx8192_e1 | 0.5000 | 5 | 5120 | — | — | — | — | 0.4478 | 0.0140 | 0.2413 | 0.0398 |
| readmission | tabicl_ctx8192_e1 | 0.7500 | 5 | 5120 | — | — | — | — | 0.4419 | 0.0186 | 0.2293 | 0.0373 |
| readmission | tabicl_ctx8192_e1 | 1.0000 | 5 | 5120 | — | — | — | — | 0.4303 | 0.0144 | 0.2191 | 0.0361 |

Trọng số 0 là CatBoost; 1 là pretrained; các giá trị giữa là phối hợp đầu ra. Đây là thăm dò sau khi xem screening trên tập con validation. Không so trực tiếp điểm trên tập con với điểm full 80 nghìn lượt, không dùng bảng này để tự động triển khai. Cần xác minh cấu hình được chọn trên đầy đủ validation.
