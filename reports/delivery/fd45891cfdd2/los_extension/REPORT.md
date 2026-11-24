# Mở rộng LOS trên development

Extension `489de08c27f3`, dựa trên run `fd45891cfdd2`. Cấu hình được ghi trước khi chạy trong manifest. Dùng lại đúng fold bệnh nhân và tám biến nhập viện. Không tính lại chỉ số test, không cập nhật kết quả test của lượt đầu.

## Động cơ và cách thực hiện

Ridge/Random Forest của lượt đầu tối ưu sai số bình phương và chưa vượt trung vị về MAE. Lượt này so sánh dummy với ba cấu hình HistGradientBoostingRegressor dùng `loss="absolute_error"`. Tắt early stopping để không tạo tập validation ngẫu nhiên theo dòng bên trong phần học. Encoder và imputer vẫn học riêng trong mỗi fold. Số vòng, độ phức tạp, seed và số luồng được cố định bằng cấu hình.

## Kết quả 5-fold CV theo bệnh nhân

| model | mae_mean | mae_std | rmse_mean | rmse_std |
| --- | --- | --- | --- | --- |
| hgb_absolute_15 | 2.2123 | 0.0113 | 3.0607 | 0.0097 |
| hgb_absolute_7 | 2.2174 | 0.0122 | 3.0654 | 0.0244 |
| hgb_absolute_regularized | 2.2186 | 0.0134 | 3.0692 | 0.0151 |
| dummy | 2.2610 | 0.0125 | 3.0156 | 0.0165 |

![MAE trên development](cv_mae.png)

Mô hình chọn: **hgb_absolute_15**. MAE trung bình giảm **0.04868 ngày** (**2.15%**) so với baseline trên cùng fold. Đây là điểm CV dùng để chọn cấu hình, không phải bằng chứng kiểm chứng độc lập. Nếu mức cải thiện nhỏ, cần trình bày đúng quy mô thay vì chỉ nói mô hình mới tốt hơn.

## Sai số OOF theo LOS thực tế

| model | los_group | n | mae | rmse |
| --- | --- | --- | --- | --- |
| dummy | 1-3 | 39416 | 1.9292 | 2.0898 |
| dummy | 4-7 | 29976 | 1.1451 | 1.5812 |
| dummy | 8-14 | 12221 | 6.0681 | 6.3651 |
| hgb_absolute_7 | 1-3 | 39416 | 1.5024 | 1.7546 |
| hgb_absolute_7 | 4-7 | 29976 | 1.4727 | 1.8791 |
| hgb_absolute_7 | 8-14 | 12221 | 6.3497 | 6.6455 |
| hgb_absolute_15 | 1-3 | 39416 | 1.4794 | 1.7343 |
| hgb_absolute_15 | 4-7 | 29976 | 1.4923 | 1.8930 |
| hgb_absolute_15 | 8-14 | 12221 | 6.3421 | 6.6385 |
| hgb_absolute_regularized | 1-3 | 39416 | 1.5002 | 1.7555 |
| hgb_absolute_regularized | 4-7 | 29976 | 1.4761 | 1.8840 |
| hgb_absolute_regularized | 8-14 | 12221 | 6.3570 | 6.6530 |

Khoảng bootstrap OOF trong `exploratory_oof_intervals.json` mang tính thăm dò: lấy mẫu theo bệnh nhân nhưng không bao gồm độ bất định của việc chọn mô hình và phụ thuộc giữa các mô hình học theo fold. Không dùng nó để tuyên bố hiệu quả trên bệnh nhân mới đã được xác nhận.

## Trạng thái kiểm chứng và sử dụng

Test gốc đã được xem ở lượt đầu; lượt mở rộng này chỉ báo cáo development. Không tạo thêm một phép chia ngẫu nhiên rồi gọi nó là kiểm chứng độc lập. Mô hình đã được học lại trên development để demo kỹ thuật, lưu riêng và được kiểm tra checksum khi nạp. Kết quả gốc trong báo cáo ban đầu giữ nguyên. Chỉ số MAE tính trước làm tròn và dự báo được chặn 1–14 ngày.

Nguồn phương pháp: [HistGradientBoostingRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html).
