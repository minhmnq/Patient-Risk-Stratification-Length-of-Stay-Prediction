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

RMSE LOS của CatBoost vẫn hơi cao hơn dummy CV (3,0200 so với 3,0156 ngày); việc chọn model theo tiêu chí MAE đã định trước. [Notebook 08](../notebooks/08_pretrained_model_comparison.ipynb) có bảng và biểu đồ chạy sẵn, kiểm checksum của các báo cáo đầu vào và không đòi hỏi raw data/weights để đọc.

Bản web version 3 đã được kiểm tra từ URL công khai với đủ năm chức năng và CSV 1.000 dòng, dùng đúng experiment ID. Bộ xuất mới giảm tổng tệp công khai xuống khoảng 1,8 MiB; hai mô hình nâng cấp khớp Python trong bộ kiểm tra 347 yêu cầu với dung sai `1e-10`. Đã sửa và kiểm tra việc từ chối boolean, khoảng trắng, số hệ 16 và số nguyên vượt độ chính xác JavaScript trong đầu vào số. Xem [quyết định triển khai](../reports/extensions/pretrained/452996191a04/PROMOTION.md) và [biên bản kiểm tra](../reports/extensions/pretrained/452996191a04/release_checks.json).

## Kết quả pretrained đã hoàn tất

Năm lượt đã hoàn thành, gồm 51 lần đánh giá ứng viên/fold và hai lần refit mô hình được chọn. Pilot TabICL 256/1.024 và TabPFN v2 512 dòng ngữ cảnh chạy một fold, 256 hồ sơ mỗi bài toán; cả ba cấu hình chưa vượt baseline tương ứng. [Kết quả pilot](../reports/extensions/pretrained/3022ae7022fe/REPORT.md).

Sau pilot, ba lượt TabICL dùng cache KV và điều chỉnh prior từ **phần học** để xử lý mất cân bằng lớp. Mỗi lượt sàng lọc dùng cùng 1.024 hồ sơ/fold, tổng 5.120 hồ sơ cho mỗi bài toán được thử. Bảng sau chỉ so sánh các điểm trên đúng tập con này, tách khỏi điểm full ở trên:

| Cấu hình | LOS MAE | Macro-F1 tái nhập viện | AP `<30` |
| --- | ---: | ---: | ---: |
| CatBoost đang dùng, trên cùng tập con | 2,1526 | 0,4491 | 0,2512 |
| [TabICL 4.096, ensemble 2](../reports/extensions/pretrained/e2c79ed78068/SCREEN_COMPARISON.md) | 2,1805 | 0,4230 | 0,2201 |
| [TabICL 8.192, ensemble 1](../reports/extensions/pretrained/7b04484331b8/SCREEN_COMPARISON.md) | 2,1681 | 0,4303 | 0,2191 |
| [TabICL 4.096 + GapEncoder 10 topics](../reports/extensions/pretrained/7211a2fbf2a3/SCREEN_COMPARISON.md) | Không thử | 0,4283 | 0,2213 |

Đã thăm dò phối hợp đầu ra với trọng số pretrained 0,1/0,25/0,5/0,75. Điểm Macro-F1 tốt nhất là 0,4528 ở 90% CatBoost + 10% TabICL 8.192, tăng 0,0037 so với CatBoost trên cùng hồ sơ, dưới ngưỡng 0,005; AP giảm nhẹ xuống 0,2509. Các phối hợp LOS đều làm MAE tăng. Vì trọng số được xem sau screening và chưa qua full validation, không triển khai các phối hợp này.

Kết luận thực nghiệm: giữ CatBoost đã qua full validation. Kết quả này chỉ áp dụng cho các cấu hình/ngữ cảnh đã thử trên CPU; chưa đánh giá pretrained trên toàn bộ validation 79.655/81.613 lượt. RAM đỉnh cao nhất quan sát được khoảng 1,87 GiB ở lượt 8.192; toàn bộ worker dùng hai luồng. Xem [runtime](../reports/extensions/pretrained/452996191a04/runtime.json) và notebook để kiểm tra phạm vi từng lượt.

Bootstrap phân lớp đã được tối ưu bằng cách mã hóa nhãn và sắp xếp điểm một lần. Trên đủ 79.655 lượt và 300 lần bootstrap, khoảng tin cậy khớp cách tính ban đầu với sai khác lớn nhất `2,8e-17`; lượt đối chiếu tối ưu mất khoảng 6,84 giây trên máy phát triển. Có thể kiểm tra lại:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/verify_fast_bootstrap.py --experiment 452996191a04
```

Các ngưỡng kỹ thuật được ghi trước kết quả full trong `configs/pretrained_promotion.json`: LOS giảm MAE ít nhất 0,5%, hoặc tái nhập viện tăng Macro-F1 ít nhất 0,005; cần thắng tối thiểu ba trong năm fold. AP lớp `<30` không được giảm quá 0,005. Lượt đầu đối chiếu HGB/RF; các lượt sau đối chiếu OOF của mô hình đang triển khai để tránh thay bằng ứng viên chỉ vượt mốc cũ. Bản đã triển khai được giữ nguyên artifact/checksum khi chạy lại phân tích. Ngưỡng này không thay thế kiểm chứng lâm sàng.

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
