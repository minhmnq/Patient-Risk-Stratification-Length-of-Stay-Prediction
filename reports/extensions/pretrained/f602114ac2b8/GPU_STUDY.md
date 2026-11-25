# Đối chứng CatBoost trên RTX 5080

Đối chứng dùng năm fold bệnh nhân của lượt UCI `fd45891cfdd2`. Mỗi lượt trong tập phát triển được dự báo đúng một lần ngoài phần học của fold, gồm 79.655 lượt cho tái nhập viện và 81.613 lượt cho số ngày nằm viện (LOS).

| Chỉ số | CatBoost đang phục vụ | Ứng viên GPU |
| --- | ---: | ---: |
| Macro-F1 tái nhập viện, trung bình 5 fold | 0,4505 | 0,4646 |
| Average Precision lớp dưới 30 ngày, trung bình 5 fold | 0,2350 | 0,2341 |
| Precision lớp dưới 30 ngày, gộp dự báo ngoài fold | 21,3% | 26,2% |
| Recall lớp dưới 30 ngày, gộp dự báo ngoài fold | 41,3% | 23,9% |
| F1 lớp dưới 30 ngày, gộp dự báo ngoài fold | 0,2811 | 0,2504 |
| MAE LOS (ngày), trung bình 5 fold | 2,2009 | 2,2033 |

Lượt đầu thử sáu cấu hình từ 600 đến 1.200 cây, độ sâu 5–8 cho cả hai bài toán. Sau khi xem dự báo ngoài fold của lượt này, nhóm thử điều chỉnh điểm từng lớp và chọn hệ số `decision_prior_power = -0.2`. Lượt hai huấn luyện lại và dùng tần suất lớp của riêng phần học trong từng fold. Với 1.000 cây sâu 8, Macro-F1 trung bình đạt 0,4546 với quyết định gốc và 0,4646 sau điều chỉnh điểm. Sự thay đổi phần lớn đến từ quy tắc chọn nhãn. [Lượt đầu](../c39e7637651a/cv_summary.csv) · [Lượt hai](cv_summary.csv)

Ứng viên có Macro-F1 cao hơn bản đang phục vụ trên cả 5 fold, đồng thời bỏ sót nhiều ca tái nhập viện sớm hơn. Các chỉ số là kết quả phát triển sau lựa chọn, vì cả hai lượt dùng cùng năm fold. Với LOS, ứng viên GPU có MAE thấp hơn mô hình đang phục vụ trên 1 trong 5 fold. Bản phân lớp đã được học lại trên toàn bộ 79.655 lượt phát triển và lưu tại máy. [Đối chiếu theo ngưỡng định trước](PROMOTION.md) · [Siêu tham số và SHA-256 của mô hình](promotion.json)

## Tái lập

Từ thư mục gốc, dùng môi trường nghiên cứu đã cài CatBoost 1.2.10 và có đầy đủ lượt thực nghiệm gốc. Cấu hình chỉ định GPU số 0. Lệnh sau đọc các fold đã lưu và ghi các kết quả mới vào `reports/extensions/pretrained/`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -u -m patient_risk.experiments.pretrained --base-run fd45891cfdd2 --config configs/pretrained_gpu.json
```

Hai lượt trên dùng mã huấn luyện tại commit `8611752` và driver NVIDIA 617.42. Mã lượt phụ thuộc vào mã nguồn, cấu hình, phiên bản thư viện và manifest gốc. CatBoost GPU có thể cho sai khác nhỏ giữa hai lần chạy cùng seed. [Hướng dẫn GPU của CatBoost](https://catboost.ai/docs/en/features/training-on-gpu)

Để đối chiếu với mô hình CPU, các dự báo ngoài fold đã được dựng lại cho hai cấu hình đã công bố. Chỉ số từng fold của cả hai khớp bảng gốc đến độ chính xác số đã lưu trước khi thực hiện bootstrap theo bệnh nhân. [Bảng đối chứng CPU](../452996191a04/cv_results.csv)
