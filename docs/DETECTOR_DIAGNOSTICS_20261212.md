# Vì sao điểm phát hiện vùng trống còn thấp?

Đánh giá ngày 12/12/2026 trên `public_v5`. Phân tích lại dự đoán đã lưu của ba detector. Thử thêm ba kích thước suy luận trên 398 ảnh validation với cùng checkpoint YOLO11n tăng cường. Số liệu test trong báo cáo này lấy từ vòng so sánh ban đầu.

YOLO11n lớp `empty_space` bỏ sót nhiều khe hẹp, thường cho điểm thấp ngay cả khi khung đã khớp và còn sai biên ở những vùng nhìn thấy. Quy tắc nhãn chưa thống nhất là một vấn đề cụ thể của dữ liệu huấn luyện. Log và các phép đối chiếu hiện có đưa ra ít căn cứ để kỳ vọng rằng chỉ kéo dài train, đổi sang YOLO11s hoặc phóng ảnh sau train sẽ giải quyết các lỗi này.

## Khe hẹp chiếm phần lớn số lỗi

Trong 181 tệp test có 1.187 khung nhãn. Bảng dùng YOLO11n ban đầu, ngưỡng tin cậy chọn trên validation là 0,221748, ghép một đối một tại IoU 0,50. Kích thước là cạnh ngắn của box khi đưa cạnh dài của ảnh về 640 px.

| Cạnh ngắn | Tìm đúng | Recall |
|---|---:|---:|
| Dưới 16 px | 6/137 | 4,38% |
| Từ 16 đến dưới 24 px | 50/326 | 15,34% |
| Từ 24 đến dưới 32 px | 96/304 | 31,58% |
| Từ 32 đến dưới 48 px | 125/297 | 42,09% |
| Từ 48 đến dưới 64 px | 64/96 | 66,67% |
| Từ 64 px trở lên | 22/27 | 81,48% |

Khung dưới 32 px chiếm 767/1.187 vùng test và 615/824 vùng YOLO11n bỏ sót. Recall ở nhóm này là 19,82%, so với 50,24% ở nhóm rộng hơn. YOLO11s cũng tìm đúng 152/767 vùng hẹp. Trong train, 3.651/5.667 khung cũng dưới 32 px ở cùng hệ quy chiếu, nên dữ liệu hiện có chứa nhiều khung hẹp cả lúc học lẫn lúc đánh giá. Phân nhóm theo kích thước cho thấy mối liên hệ mạnh, chưa cô lập ảnh hưởng của nền, góc nhìn, nhãn và nguồn ảnh. [Thống kê từ dự đoán đã lưu](../outputs/audits/public_v5_diagnostics_20261212/saved_predictions_analysis.json)

## Điểm thấp và sai biên là hai dạng lỗi khác nhau

| Tình trạng 824 vùng bị bỏ sót | Số vùng |
|---|---:|
| Có khung đã lưu đạt IoU 0,50, nhưng điểm dưới ngưỡng | 554 |
| Khung qua ngưỡng gần vùng nhãn, chỉ đạt IoU từ 0,25 đến dưới 0,50, và không có khung đã lưu đạt 0,50 | 61 |
| Không có khung đã lưu đạt IoU 0,50 và không có khung qua ngưỡng đạt IoU 0,25 | 209 |

Trung vị điểm của khung khớp tốt nhất theo điểm trong nhóm 554 là 0,0302. Trong 269 khung báo nhầm, 125 giao với một khung nhãn ở IoU 0,10 đến dưới 0,50, 18 giao với khung nhãn đã được dự đoán khác ghép đúng, 120 có IoU dưới 0,10 trên ảnh dương và 6 nằm trên ảnh âm tính. Sau NMS ở IoU 0,70, điểm sàn xuất dự đoán 0,001 và tối đa 100 khung mỗi ảnh, các số này mô tả những khung còn trong tệp dự đoán. [Dự đoán và phân rã lỗi](../outputs/audits/public_v5_diagnostics_20261212/saved_predictions_analysis.json)

AP50 của YOLO11n là 37,03% và AP75 là 4,79%. Với cùng ngưỡng 0,221748, siết độ khớp từ IoU 0,50 lên 0,75 làm số khung đúng giảm từ 363 xuống 118. Đây là lý do mAP50–95 còn thấp khi chấm nhiều mức khớp biên. Trong các ca validation đã xem, có khung IoU 0,88 nhưng điểm 0,203, và khung điểm 0,580 nhưng IoU chỉ 0,35. Hai ca có biên tranh luận cần xác nhận lại trên ảnh. [Sáu ca validation kèm ảnh phóng to](../outputs/audits/public_v5_val_yolo11n_review_001/README.md)

Giảm ngưỡng từ 0,221748 xuống 0,10 trong phép tính mô tả trên dự đoán test đã lưu giúp Recall tăng từ 30,58% lên 41,20%, nhưng Precision giảm từ 57,44% xuống 44,41% và số box báo nhầm tăng từ 269 lên 612. Trên validation của lượt ban đầu, cùng thay đổi làm F1 giảm từ 46,88% xuống 43,32%. AP dùng thứ hạng điểm của các dự đoán đã lưu nên không đổi trong phép tính này. Ngưỡng test trên chỉ minh họa đánh đổi. [Bảng đầy đủ](../outputs/audits/public_v5_diagnostics_20261212/saved_predictions_analysis.json)

## Tín hiệu huấn luyện từ nhãn và độ đa dạng của ảnh

- **Cách chốt nhãn Retail đã thay đổi giữa các phiên bản.** Khi gộp ở `public_v4`, mã đóng gói cho phép đưa đề xuất nguồn nhóm 6 vào lớp `empty_space` dưới mã `batch_source_empty`. `public_v5` kế thừa các khung đó. Ledger có **2.109/5.667 khung train** thuộc loại này, tức 37,2% toàn bộ khung train. Nhóm 6 ở đây là cờ tự động yêu cầu xem thêm bối cảnh hoặc biên, ví dụ khi khung giao nhãn sản phẩm. Nó không xác nhận 2.109 khung sai. Nó cho biết một phần lớn tín hiệu dương dựa vào quyết định dùng nhãn nguồn theo lô thay vì được xác nhận là “trống thật” theo quy tắc sáu nhóm. [Mã đóng gói](../src/psmart/build_public_v4.py#L26) · [Ledger từng khung](../data/processed/public_v4/retail_boxes.csv) · [Quy tắc sáu nhóm](../data/working/label_review/relabel_001/labeling_rules.md)
- **Có dấu hiệu thừa nhãn và thiếu nhãn trên mẫu đã rà.** Audit trực quan trước đây trên 26 ảnh Policenta/FYP chỉ ra khung trên khoảng hở dọc dãy lon, khung nghi là viền kệ và hai vùng lộ mặt kệ chưa có khung. Hai vùng sau còn cần xác nhận. Khi khe tự nhiên được gán dương và một khe thật tương tự bị bỏ nhãn, mô hình nhận tín hiệu học trái nhau. Kết quả đo cũng có thể tính dự đoán đúng về mặt quan sát là báo nhầm. Chưa có tỷ lệ sai nhãn đại diện cho cả gói. [Audit độ đầy đủ nhãn](../outputs/audits/label_completeness_20261210T193823583405Z/report.md)
- **Số ảnh không phản ánh đầy đủ độ đa dạng.** FYP chỉ đóng góp 67 ảnh train, thuộc một nhóm liên kết được ghi trong manifest, và 0 ảnh âm. Trên 17 ảnh FYP validation, mAP50–95 của YOLO11n ban đầu là 22,27%; trên 40 ảnh test đại diện SHA-256, chỉ số còn 8,70%. Độ khó, thành phần và nguồn nhãn đều thay đổi giữa các tập, nên không thể gán mức giảm cho một yếu tố riêng. Retail có 595 ảnh train, nhưng chỉ 19 ảnh test và 75/93 khung test của nguồn này hẹp dưới 32 px. [Thống kê manifest](../outputs/audits/public_v5_diagnostics_20261212/saved_predictions_analysis.json) · [Kết quả theo nguồn](EXPERIMENTS.md)
- **Âm tính khó còn ít.** Bộ train có 88/1.344 ảnh âm và test có 8/181. Hai ca âm tính đã xem cho thấy YOLO11n khoanh vách và chai tối màu. Với SSDLite320, log ghi cơ chế chọn mẫu nền lấy số anchor âm theo số anchor dương trong từng ảnh, nên ảnh chỉ có nền không đóng góp loss phân loại nền theo cách train hiện tại. Trên test SSDLite cảnh báo sai ở 7/8 ảnh âm. Độ phân giải 320, cách huấn luyện và kiến trúc cùng khác YOLO, nên chưa đo riêng tác động của cơ chế này. [Ví dụ validation](../outputs/audits/public_v5_val_yolo11n_review_001/README.md) · [Metadata SSDLite](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/ssdlite/selection.json)

## Kết quả kiểm tra epoch và độ phân giải

Ở YOLO11n ban đầu, box loss train giảm từ 1,777 ở epoch 14 xuống 1,187 ở epoch 26, trong khi box loss validation tăng từ 2,232 lên 2,411 và mAP50–95 của bộ chấm Ultralytics giảm từ 16,87% xuống 12,58%. Đây là dấu hiệu mô hình tiếp tục khớp train nhưng giảm chất lượng validation. Hai YOLO ban đầu đều chọn epoch 14 và dừng ở epoch 26. YOLO11n bổ sung biến đổi độ sáng, góc và tỉ lệ chọn epoch 19, dừng ở 31 và nâng mAP50–95 của bộ chấm chung trên validation từ 17,61% lên 20,29%. Kết quả một seed cho thấy cấu hình mới có triển vọng. [Log epoch](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/yolo11n/train/results.csv) · [Run tăng cường](../outputs/train/prompt6a_public_v5_yolo11n-light_20261211T113446Z_t05i9exd/validation_results.json)

Policenta có 682/1.344 ảnh train và tất cả ảnh từ nguồn này trong gói đều 416×416. FYP và Retail là 640×640. Phép đo sau giữ cùng checkpoint tăng cường, cùng ảnh và bộ chấm, thay đổi riêng tham số kích thước suy luận. Mỗi kích thước có ngưỡng tối đa F1 riêng trên validation. Cột cuối giữ tối đa 522 khung báo nhầm và 10 ảnh âm bị cảnh báo, bằng mức của cấu hình 640.

| Kích thước suy luận | mAP50–95 | F1 | Vùng hẹp tìm đúng ở cùng mức báo nhầm |
|---:|---:|---:|---:|
| 640 | 20,29% | 49,78% | 369/1.187 |
| 960 | 16,48% | 45,51% | 340/1.187 |
| 1.280 | 11,29% | 38,47% | 283/1.187 |

Tăng kích thước ảnh lúc suy luận với checkpoint học ở 640 làm điểm giảm cả ba nguồn. Upscale dữ liệu đã xuất cũng không khôi phục chi tiết ảnh trước resize. Ảnh gốc rõ hơn, cách chụp gần hơn hoặc train và suy luận theo cùng cách lấy ảnh là các câu hỏi thực nghiệm khác. [Kết quả kiểm tra độ phân giải](../outputs/audits/public_v5_diagnostics_20261212/validation_resolution_results.json)

## Bước cải tiến có thể kiểm chứng

1. Tạo một lô validation được rà toàn ảnh theo cùng quy tắc và chốt trước khi so các lượt mới. Ưu tiên vùng Retail có mã `batch_source_empty`, vùng hẹp có biên khó và ảnh âm có vách, chai tối, khe tự nhiên. Phân biệt rõ khung thiếu, khung dư và sai biên. Có thể chấm cùng dự đoán trên nhãn cũ và nhãn đã rà của lô này để đo phần chênh do nhãn.
2. Dùng YOLO11n 640 có tăng cường làm mốc. So một lượt sửa nhãn hoặc bổ sung ảnh độc lập có chất lượng tốt hơn. Giữ cùng validation theo nhóm, báo Recall khe hẹp và số cảnh báo sai ngoài mAP và F1. Dùng ảnh rõ hoặc chụp gần hơn nếu cần làm khe đủ lớn; kiểm tra cả những trường hợp dễ nhầm.
3. Sau khi chốt cấu hình và ngưỡng từ validation, kiểm tra riêng trên ảnh PS MART đã chốt nhãn và nhóm cảnh. Nếu chỉ đủ một số ca tại cửa hàng, báo kết quả theo phạm vi các ca đó.

Các phép đo mới dùng [mã phân tích](../outputs/audits/public_v5_diagnostics_20261212/diagnose.py) với launcher dự án. Chạy hai bước `offline` và `resolution` với cùng `--output` là một thư mục mới dưới `outputs/audits` để tái lập. Kết quả ở 640 tái lập đúng các chỉ số validation lưu của checkpoint.
