# Thực nghiệm pretrained và nâng cấp dự báo

Ngày bắt đầu: 25/11/2026. Dữ liệu, thời điểm dự báo và fold bệnh nhân giữ nguyên từ run `fd45891cfdd2`. Không tính lại test để tối ưu phiên bản mới.

## Các mô hình đã tích hợp

| Mô hình | Cách sử dụng | Phạm vi |
| --- | --- | --- |
| TabICLv2 | Checkpoint classification và regression chính thức; LOS lấy median; cache biểu diễn để tiết kiệm RAM | Pilot CPU, tăng lượng ngữ cảnh theo ngân sách |
| TabPFN v2 | Hai checkpoint default; LOS lấy median | Đối chứng pretrained phù hợp CPU và giấy phép |
| CatBoost | Huấn luyện trên toàn bộ phần học của từng fold; MAE cho LOS, MultiClass cân bằng lớp cho tái nhập viện | Đối chứng đầy đủ dữ liệu; không gọi là pretrained |
| HGB / Random Forest hiện tại | Đọc OOF đã lưu; không dùng mô hình refit toàn development để đánh giá lại development | Mốc đối chiếu trên đúng những dòng validation |

Máy phát triển có Intel i5-1135G7, đồ họa Iris Xe và khoảng 8 GiB RAM. Chưa có CUDA. Vì vậy pilot bắt đầu với ngữ cảnh 256–1.024 dòng cho TabICL và 512 dòng cho TabPFN v2; đây không phải kết quả của pretrained dùng toàn bộ 80 nghìn dòng học. So sánh cần ghi rõ giới hạn tài nguyên này.

TabPFN-3.5 có điều khoản riêng cấm hosted/API kể cả miễn phí nếu chưa có giấy phép bổ sung. Phiên bản này không nằm trong danh sách checkpoint được tải cho demo. TabPFN v2 dùng Prior Labs License v1.1 (Apache 2.0 bổ sung attribution); TabICL dùng BSD 3-Clause cho phần tabular. Khi triển khai hoặc phân phối weights cần giữ thông báo tương ứng. Nguồn: [TabPFN-3.5 license](https://huggingface.co/Prior-Labs/tabpfn_3_5/blob/main/LICENSE), [TabPFN v2 license](https://huggingface.co/Prior-Labs/TabPFN-v2-clf/blob/main/LICENSE.txt), [TabICL license](https://github.com/soda-inria/tabicl/blob/main/LICENSE).

## Cài đặt và chạy

Giữ môi trường `.venv` ban đầu để kiểm tra checksum, phiên bản và phục vụ demo cũ. Tạo môi trường bổ sung `.venv-pretrained` qua:

```powershell
.\scripts\setup_pretrained.ps1
.\scripts\run_pretrained.ps1
```

Môi trường mới tái sử dụng các thư viện nghiên cứu đã khóa từ `.venv` qua file `.pth`; những thư viện mới chỉ cài vào `.venv-pretrained`. `requirements-pretrained-lock.txt` khóa phần bổ sung, gồm PyTorch CPU. Không ghi đè thư viện của môi trường gốc. Vì dùng overlay, giữ nguyên cả hai thư mục khi chạy tại workspace này.

Checkpoint được tải từ tác giả ở revision cố định và đối chiếu SHA-256/size trong `configs/pretrained_checkpoints.json`. Tổng weights khoảng 300 MB. Không tải model thông qua một luồng đăng nhập hoặc trình duyệt tự động.

`run_pretrained.ps1` chạy các cấu hình tuần tự, mặc định pilot rồi CatBoost full. Mỗi worker dùng hai luồng, có giới hạn RSS 2,5 GiB và ba giờ cho mỗi cấu hình. Chạy lại lệnh để dùng checkpoint đã xác minh. Trạng thái ở `artifacts/pretrained/queue.json`, log theo cấu hình ở cùng thư mục.

Có thể chạy một cấu hình riêng:

```powershell
.\scripts\run_pretrained.ps1 -Config configs/pretrained_pilot.json
```

## Tính đúng của thực nghiệm

- Đối chiếu SHA-256 CSV, mã nguồn gốc và các phiên bản thư viện trước khi đọc development. Chỉ bệnh nhân development vào fit và CV.
- Dùng lại fold hồi quy và phân lớp gốc, không chia ngẫu nhiên theo từng lượt khám. Xác nhận không giao bệnh nhân giữa phần học và validation.
- Ngữ cảnh hiện tại lấy mẫu theo bệnh nhân với seed cố định, không dùng nhãn để chọn. ID chỉ dùng kiểm tra và chia nhóm, không vào đặc trưng.
- LOS giữ đúng tám biến nhập viện; không đưa chẩn đoán cuối đợt, xét nghiệm, thuốc hoặc LOS thực tế vào đầu vào.
- Mỗi batch lưu chỉ số dòng và SHA-256. Resume từ checkpoint chỉ khi nội dung và thứ tự dòng khớp; completed OOF được kiểm tra lại chỉ số.
- Pilot có nhãn riêng và không được phép thay model đang phục vụ. Lượt full phải có đúng năm fold và phủ toàn bộ development validation.
- Các khoảng bootstrap sau lựa chọn mô hình chỉ là phân tích OOF thăm dò, không phải kiểm chứng độc lập.

## Điều kiện nâng cấp demo

Lượt full [`452996191a04`](../reports/extensions/pretrained/452996191a04/REPORT.md) hoàn tất trên 81.613 lượt LOS và 79.655 lượt tái nhập viện, mỗi lượt được dự báo đúng một lần ngoài phần học của fold:

| Bài toán / chỉ số | Mô hình trước | CatBoost được chọn |
| --- | ---: | ---: |
| LOS: MAE CV (ngày) | 2,2123 | 2,2009 |
| LOS: RMSE CV (ngày) | 3,0607 | 3,0200 |
| Tái nhập viện: Macro-F1 CV | 0,4334 | 0,4505 |
| Tái nhập viện: AP `<30` CV | 0,2181 | 0,2350 |

LOS chọn depth 5, tái nhập viện chọn depth 7, đều 600 cây. Cả hai thắng mô hình hiện tại trên cả năm fold và vượt ngưỡng kỹ thuật. Mức giảm MAE LOS chỉ khoảng 0,0114 ngày (16 phút), cần diễn giải đúng quy mô. Những chỉ số này là CV sau lựa chọn; chưa có test độc lập mới.

Bản web version 2 đã được kiểm tra từ URL công khai với đủ năm chức năng và CSV 1.000 dòng, dùng đúng experiment ID. Bộ xuất mới giảm tổng tệp công khai xuống khoảng 1,8 MiB; hai mô hình nâng cấp khớp Python trong bộ kiểm tra 329 yêu cầu với dung sai `1e-10`. Xem [quyết định triển khai](../reports/extensions/pretrained/452996191a04/PROMOTION.md).

Pretrained đã chạy thật với các checkpoint được xác minh, nhưng pilot nhỏ chưa vượt mốc hiện có. Các lượt sàng lọc tiếp theo dùng TabICL 4.096 / 8.192 dòng ngữ cảnh, cache KV và điều chỉnh prior từ **phần học** để xử lý mất cân bằng lớp. Đây vẫn là sàng lọc trên tập con validation, không tự động được triển khai.

Bootstrap phân lớp đã được tối ưu bằng cách mã hóa nhãn và sắp xếp điểm một lần. Trên đủ 79.655 lượt và 300 lần bootstrap, khoảng tin cậy khớp cách tính ban đầu với sai khác lớn nhất `2,8e-17`; lượt đối chiếu tối ưu mất khoảng 6,84 giây trên máy phát triển. Có thể kiểm tra lại:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/verify_fast_bootstrap.py --experiment 452996191a04
```

Các ngưỡng kỹ thuật được ghi trước kết quả full trong `configs/pretrained_promotion.json`: LOS giảm MAE ít nhất 0,5% so với HGB, hoặc tái nhập viện tăng Macro-F1 ít nhất 0,005 so với RF; cần thắng tối thiểu ba trong năm fold. AP lớp `<30` không được giảm quá 0,005. Ngưỡng này không thay thế kiểm chứng lâm sàng.

Sau khi một lượt full hoàn tất:

```powershell
.\.venv-pretrained\Scripts\python.exe -X utf8 scripts/analyze_pretrained.py --experiment RUN_ID --refit
```

Script xác minh toàn bộ OOF, đối chiếu model hiện tại, tạo bootstrap theo bệnh nhân và chỉ refit ứng viên vượt điều kiện trên development. `promotion.json` ghi rõ `approved` và `deployed`; qua ngưỡng chưa có nghĩa đã triển khai.

Nếu model được chọn là CatBoost, có thể xuất mô hình numeric/one-hot sang bộ suy luận web, kiểm tra lại bằng Python trước khi publish:

```powershell
.\.venv-pretrained\Scripts\python.exe -X utf8 scripts/build_shared_web.py --experiment RUN_ID
.\.venv-pretrained\Scripts\python.exe -X utf8 scripts/check_shared_web.py --experiment RUN_ID
```

Chỉ hỗ trợ các split số thực; exporter sẽ từ chối CTR/categorical split không được triển khai. Kiểm tra phải khớp cả LOS, ba điểm lớp, nhãn, phân cụm, luật và CSV. Model pretrained trực tiếp cần thiết kế phục vụ riêng; không gắn nhãn một model CatBoost là pretrained.

Báo cáo từng lượt nằm trong `reports/extensions/pretrained/<RUN_ID>/`. Dữ liệu ngữ cảnh, checkpoint và model refit ở `artifacts/`, đều nằm ngoài Git và ngoài tệp web công khai.
