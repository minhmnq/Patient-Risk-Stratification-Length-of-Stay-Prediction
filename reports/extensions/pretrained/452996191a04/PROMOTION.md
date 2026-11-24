# Đối chiếu trước khi thay mô hình

| task | approved | gain | winning_folds | candidate_cv_mean | current_cv_mean | model |
| --- | --- | --- | --- | --- | --- | --- |
| los | True | 0.0052 | 5 | 2.2009 | 2.2123 | catboost_depth5 |
| readmission | True | 0.0171 | 5 | 0.4505 | 0.4334 | catboost_depth7 |

Ngưỡng được ghi trước lượt full trong configs/pretrained_promotion.json. Đây là kết quả development sau lựa chọn; chưa có kiểm chứng test độc lập mới. Bootstrap OOF chỉ thăm dò và không bao gồm bất định chọn mô hình. `approved` chỉ là qua điều kiện kỹ thuật, không phải đã triển khai hoặc đã xác nhận lâm sàng.
