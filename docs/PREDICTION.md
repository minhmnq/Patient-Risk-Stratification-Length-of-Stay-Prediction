# Dự báo CSV bằng mô hình đã học

Hai thời điểm dự báo có bộ đầu vào riêng. Mô hình và checksum đã có tại workspace sau khi chạy thực nghiệm. Cài môi trường theo README trước khi chạy lệnh.

## LOS lúc nhập viện

Mô hình chính của lượt đầu là dummy dự báo trung vị 4 ngày, vì nó có MAE CV tốt nhất trong nhóm cấu hình ban đầu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m patient_risk.serving.predict --base-run fd45891cfdd2 --task los --input examples/admission.csv --output artifacts/predictions/los_initial.csv
```

Dùng mô hình LOS mở rộng, được chọn trên development và chưa đánh giá test độc lập:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m patient_risk.serving.predict --base-run fd45891cfdd2 --task los --los-extension 489de08c27f3 --input examples/admission.csv --output artifacts/predictions/los_extension.csv
```

Tám cột bắt buộc: `age`, `gender`, `race`, `admission_type_id`, `admission_source_id`, `number_outpatient`, `number_emergency`, `number_inpatient`. Tuổi dùng khoảng như `[60-70)`. Ba biến tiền sử là số nguyên không âm. Các cột ID, nhãn và biến cuối đợt không được đưa vào mô hình. Kết quả `predicted_days` là số ngày chưa làm tròn, đã chặn trong 1–14 theo phạm vi dữ liệu.

## Tái nhập viện lúc xuất viện

```powershell
.\.venv\Scripts\python.exe -X utf8 -m patient_risk.serving.predict --base-run fd45891cfdd2 --task readmission --input examples/discharge.csv --output artifacts/predictions/readmission.csv
```

Dùng các cột trong mẫu `examples/discharge.csv`: biến nhập viện, chuyên khoa, chẩn đoán, thuốc, xét nghiệm, thống kê đợt, LOS và mã xuất viện. Cột `readmitted` không cần có. Giá trị chuỗi `None` của xét nghiệm được giữ đúng nghĩa chưa làm xét nghiệm; không thay bằng ô thiếu. Những lượt tử vong/hospice được từ chối vì nằm ngoài cohort huấn luyện phân lớp.

Kết quả gồm nhãn ba lớp và `score_lt30`, `score_gt30`, `score_no`. Tổng điểm mỗi lượt bằng 1 theo đầu ra mô hình, nhưng chưa được hiệu chỉnh và chưa phải xác suất lâm sàng đã xác nhận. Ba dòng demo là dữ liệu giả, không có nhãn đúng để đo độ chính xác.

## Kiểm tra và dấu vết

- Kiểm tra cột bắt buộc, kiểu số, khoảng tuổi và mức thuốc/xét nghiệm trước khi dự báo.
- Chỉ nạp mô hình cục bộ đúng checksum của lượt thực nghiệm; kiểm tra phiên bản thư viện và mã tiền xử lý.
- ID tùy chọn được giữ nguyên để đối chiếu; `input_row` bắt đầu từ 1 theo thứ tự dòng dữ liệu.
- Tệp JSON cạnh CSV ghi hash đầu vào, đầu ra, mô hình, danh sách biến và trạng thái kiểm chứng.
- Không ghi đè lên chính CSV đầu vào. Không tự động thêm dữ liệu vừa dự báo vào tập học.

ZIP bàn giao tổng hợp không kèm model nhị phân. Trên máy khác, chạy lại thực nghiệm hoặc chuyển các mô hình cùng manifest và checksum từ workspace đã kiểm tra. Không nạp joblib nhận từ nguồn không tin cậy.
