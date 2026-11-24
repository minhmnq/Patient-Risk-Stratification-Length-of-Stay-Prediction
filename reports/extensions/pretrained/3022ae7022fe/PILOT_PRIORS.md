# Điều chỉnh quyết định theo prior lớp

| model | fold | prior_power | rows | macro_f1 | early_ap | early_prevalence |
| --- | --- | --- | --- | --- | --- | --- |
| tabicl_ctx256 | 0 | 0.0000 | 256 | 0.3428 | 0.1099 | 0.0898 |
| tabicl_ctx256 | 0 | 0.2500 | 256 | 0.3365 | 0.1100 | 0.0898 |
| tabicl_ctx256 | 0 | 0.5000 | 256 | 0.3250 | 0.1099 | 0.0898 |
| tabicl_ctx256 | 0 | 0.7500 | 256 | 0.3050 | 0.1091 | 0.0898 |
| tabicl_ctx256 | 0 | 1.0000 | 256 | 0.3399 | 0.1089 | 0.0898 |
| tabicl_ctx1024 | 0 | 0.0000 | 256 | 0.3472 | 0.1411 | 0.0898 |
| tabicl_ctx1024 | 0 | 0.2500 | 256 | 0.3518 | 0.1371 | 0.0898 |
| tabicl_ctx1024 | 0 | 0.5000 | 256 | 0.3518 | 0.1386 | 0.0898 |
| tabicl_ctx1024 | 0 | 0.7500 | 256 | 0.3556 | 0.1385 | 0.0898 |
| tabicl_ctx1024 | 0 | 1.0000 | 256 | 0.3996 | 0.1389 | 0.0898 |
| tabpfn_v2_ctx512 | 0 | 0.0000 | 256 | 0.2422 | 0.0908 | 0.0898 |
| tabpfn_v2_ctx512 | 0 | 0.2500 | 256 | 0.2573 | 0.0905 | 0.0898 |
| tabpfn_v2_ctx512 | 0 | 0.5000 | 256 | 0.2621 | 0.0905 | 0.0898 |
| tabpfn_v2_ctx512 | 0 | 0.7500 | 256 | 0.2892 | 0.0905 | 0.0898 |
| tabpfn_v2_ctx512 | 0 | 1.0000 | 256 | 0.3116 | 0.0905 | 0.0898 |

Thăm dò sau khi xem pilot, không phải kết quả độc lập hoặc điều kiện triển khai. Prior chỉ tính từ phần học của fold; nhãn validation không dùng tính trọng số. Các điểm sau điều chỉnh không phải xác suất đã hiệu chỉnh. Cần xác minh cấu hình trên đầy đủ fold trước khi thay model.
