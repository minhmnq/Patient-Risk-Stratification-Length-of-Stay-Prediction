# Đối chiếu trước khi thay mô hình

| task | approved | gain | winning_folds | candidate_cv_mean | current_cv_mean | model |
| --- | --- | --- | --- | --- | --- | --- |
| los | False | -0.0011 | 1 | 2.2033 | 2.2009 | catboost_gpu_d8_1000 |
| readmission | True | 0.0141 | 5 | 0.4646 | 0.4505 | catboost_gpu_d8_1000_prior_m02 |

Ngưỡng được ghi trước lượt full trong configs/pretrained_promotion.json. Đây là kết quả development sau lựa chọn; chưa có kiểm chứng test độc lập mới. Bootstrap OOF chỉ thăm dò và không bao gồm bất định chọn mô hình. `approved` chỉ là qua điều kiện kỹ thuật, không phải đã triển khai hoặc đã xác nhận lâm sàng.
