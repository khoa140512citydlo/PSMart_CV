# Kết quả Policenta V3 · 13/12/2026

[Mở web](http://127.0.0.1:8765/#kiem-tra) · [Báo cáo PDF](../deliverables/v3/baseline_report.pdf) · [Bản khóa](../data/processed/policenta_void_3class_v3/lock.json) · [Sổ lệnh](POLICENTA_V3_RUNBOOK.md) · [Rà nhãn](POLICENTA_V3_DATA.md) · [Đối chứng A–D](POLICENTA_V3_TRIALS.md)

**YOLO11n là mô hình trình diễn**, được chọn trước test nhờ mAP50–95 validation cao nhất là 16,41%. Trên 106 ảnh test có thể chấm, mô hình này tìm đúng 215/349 (61,6%) khoảng trống G1. Trong số đó có 108 khe hẹp. Mô hình báo nhầm 111 khung G1 và bỏ sót 134. Chỉ G1 gợi ý kiểm tra kệ.

## Một bộ dữ liệu, một lần chấm cho mỗi mô hình

Bốn cấu hình cùng dùng Policenta v15 đã rà, cùng ảnh, thứ tự lấy mẫu, biến đổi, quy tắc bỏ qua, bộ chấm và seed 42. Train giữ 682 ảnh, 612 ảnh đủ căn cứ để học. Có 179/197 ảnh validation và 106/112 ảnh test được chấm. Không đưa 54 ảnh liên quan test vào bất kỳ phép đo nào. Không có ảnh âm ba lớp được con người xác nhận, nên chưa thể đo tỷ lệ báo nhầm trên kệ hoàn toàn không có mục tiêu.

Chọn chính sách D sau các lượt ngắn YOLO11n. Dùng RTX 4060, FP32, batch 4, tối đa 30 epoch với patience 15, mỗi epoch 612 lượt ảnh và 153 bước cập nhật. [Ngân sách](../outputs/experiments/policenta_v3_01/plan.json) được chốt từ pilot để hoàn tất cả bốn lượt tuần tự trên một GPU. Chỉ có một seed nên chưa đo được độ biến động giữa các seed. [Khóa trước test](../outputs/experiments/policenta_v3_01/pretest_seal.json) có SHA-256 `2094cdd290254417fc4667396c7ebb7ffc73f098b1a30a5cbf9eb04eb2d34704`.

| Mô hình | Checkpoint tốt nhất / epoch chạy | Bước cập nhật | Ngưỡng | Phút train | mAP50–95 train | mAP50–95 val | Chênh train − val (điểm %) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [SSDLite320](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/ssdlite/selection.json) | 29 / 30 | 4.590 | 0,236245 | 8,6 | 8,90% | 4,81% | +4,09 |
| [YOLO11n](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/selection.json) | 28 / 30 | 4.590 | 0,229903 | 15,7 | 36,83% | 16,41% | +20,42 |
| [YOLO11s](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/yolo11s/selection.json) | 24 / 30 | 4.590 | 0,312583 | 17,5 | 29,63% | 16,08% | +13,55 |
| [YOLO26n](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/yolo26n/selection.json) | 25 / 30 | 4.590 | 0,218936 | 19,7 | 37,62% | 15,48% | +22,13 |

Cả bốn lượt kết thúc đủ 30 epoch. Mỗi lượt có 4.590 lần cập nhật và không có batch nào bị bỏ qua hoàn toàn. Cùng 18.360 lượt ảnh, trong đó 13.220 lượt thay đổi pixel, 5.140 lượt dùng lại ảnh gốc sau khi loại phép biến đổi quá mức. Tổng số khung đi qua trình nạp lần lượt là 55.452 G1, 7.213 G2 và 34.515 G3, tính cả lượt gặp lại. Đây là số lần tiếp xúc trong huấn luyện. Số khung gốc giữ nguyên.

SSDLite dùng ảnh RGB 320 × 320, chuẩn hóa và đổi cỡ bên trong Torchvision, lấy mẫu âm khó, AdamW với tốc độ học 0,0001. Ba YOLO dùng letterbox 640 × 640, AdamW với tốc độ học ban đầu 0,001. YOLO11 lọc trùng bằng NMS, YOLO26n dùng đầu ra end-to-end. Đây là so sánh cấu hình hoàn chỉnh. Dùng điểm sau khi nạp lại checkpoint. Biểu đồ học trong PDF có thể lệch nhẹ do làm tròn và lưu trọng số. Điểm train đo trên ảnh gốc, mỗi ảnh một lần, tắt biến đổi và giữ nguyên ngưỡng validation.

## Kết quả ở ngưỡng đã khóa

Chọn checkpoint theo mAP50–95 validation. Mỗi mô hình dùng ngưỡng cho micro-F1 cao nhất tại IoU 0,50 trên validation. Nếu có nhiều ngưỡng cùng điểm thì chọn ngưỡng cao hơn. Chọn mô hình theo mAP50–95 validation, nếu hòa xét Recall G1 hẹp rồi số báo nhầm G1. AP dùng danh sách dự đoán xếp theo độ tin cậy trước khi lọc bằng ngưỡng vận hành. mAP là trung bình AP của các lớp có mẫu. Precision, Recall và F1 toàn bộ dùng tổng số khung. mAP không đo phần trăm ảnh đúng.

### Validation · 817 khung

| Mô hình | mAP50 | mAP50–95 | So với SSDLite (điểm % mAP50–95) | Precision | Recall | F1 | TP / FP / FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [SSDLite320](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/validation_results.json) | 14,52% | 4,81% | Mốc | 31,17% | 28,15% | 29,58% | 230 / 508 / 587 |
| [YOLO11n](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/validation_results.json) | 38,79% | 16,41% | +11,60 | 52,75% | 56,30% | 54,47% | 460 / 412 / 357 |
| [YOLO11s](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/validation_results.json) | 37,31% | 16,08% | +11,27 | 61,79% | 49,08% | 54,71% | 401 / 248 / 416 |
| [YOLO26n](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/validation_results.json) | 36,57% | 15,48% | +10,68 | 54,46% | 50,06% | 52,17% | 409 / 342 / 408 |

| Mô hình | G1 đúng / chuẩn | G1 báo nhầm | G1 bỏ sót | G1 hẹp đúng / chuẩn | G2 đúng / chuẩn | G3 đúng / chuẩn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SSDLite320 | 169/427 (39,6%) | 205 | 258 | 47/216 (21,8%) | 1/43 (2,3%) | 60/347 (17,3%) |
| YOLO11n | 306/427 (71,7%) | 184 | 121 | 128/216 (59,3%) | 10/43 (23,3%) | 144/347 (41,5%) |
| YOLO11s | 272/427 (63,7%) | 99 | 155 | 112/216 (51,9%) | 0/43 (0,0%) | 129/347 (37,2%) |
| YOLO26n | 283/427 (66,3%) | 165 | 144 | 115/216 (53,2%) | 4/43 (9,3%) | 122/347 (35,2%) |

### Test · 533 khung

| Mô hình | mAP50 | mAP50–95 | So với SSDLite (điểm % mAP50–95) | Precision | Recall | F1 | TP / FP / FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [SSDLite320](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/test/results.json) | 12,15% | 3,41% | Mốc | 34,81% | 25,14% | 29,19% | 134 / 251 / 399 |
| [YOLO11n](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/test/results.json) | 35,52% | 14,45% | +11,04 | 51,17% | 53,47% | 52,29% | 285 / 272 / 248 |
| [YOLO11s](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/test/results.json) | 34,07% | 13,83% | +10,42 | 63,40% | 44,84% | 52,53% | 239 / 138 / 294 |
| [YOLO26n](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/test/results.json) | 33,46% | 13,61% | +10,20 | 52,22% | 46,34% | 49,11% | 247 / 226 / 286 |

| Mô hình | G1 đúng / chuẩn | G1 báo nhầm | G1 bỏ sót | G1 hẹp đúng / chuẩn | G2 đúng / chuẩn | G3 đúng / chuẩn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SSDLite320 | 105/349 (30,1%) | 106 | 244 | 30/201 (14,9%) | 0/38 (0,0%) | 29/146 (19,9%) |
| YOLO11n | 215/349 (61,6%) | 111 | 134 | 108/201 (53,7%) | 6/38 (15,8%) | 64/146 (43,8%) |
| YOLO11s | 181/349 (51,9%) | 57 | 168 | 89/201 (44,3%) | 1/38 (2,6%) | 57/146 (39,0%) |
| YOLO26n | 199/349 (57,0%) | 120 | 150 | 102/201 (50,7%) | 7/38 (18,4%) | 41/146 (28,1%) |

G1 hẹp có cạnh ngắn dưới 32 px khi quy cạnh dài ảnh về 640 px. Toàn bộ G2 cũng nằm dưới ngưỡng kích thước này. Không loại vùng khó để tăng điểm.

## Tìm đúng vị trí và phân loại tại vị trí đã ghép

Ghép một đối một tại IoU ít nhất 0,50, chưa xét lớp. Các phân số đúng lớp chỉ tính trên những vị trí ghép được. Mỗi cặp lỗi ghi số lần nhầm hướng đi và hướng ngược lại. Ví dụ G1 ↔ G2 ghi G1 thành G2 trước, rồi G2 thành G1. Bộ chấm cả vị trí lẫn lớp thực hiện một phép ghép riêng.

| Test | Định vị TP / FP / FN | Precision | Recall | F1 | Đúng lớp / cặp ghép | G1 ↔ G2 | G1 ↔ G3 | G2 ↔ G3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SSDLite320 | 137 / 248 / 396 | 35,58% | 25,70% | 29,85% | 133/137 (97,08%) | 1 / 1 | 2 / 0 | 0 / 0 |
| YOLO11n | 309 / 248 / 224 | 55,48% | 57,97% | 56,70% | 282/309 (91,26%) | 9 / 4 | 10 / 4 | 0 / 0 |
| YOLO11s | 259 / 118 / 274 | 68,70% | 48,59% | 56,92% | 238/259 (91,89%) | 3 / 3 | 12 / 3 | 0 / 0 |
| YOLO26n | 263 / 210 / 270 | 55,60% | 49,34% | 52,29% | 246/263 (93,54%) | 4 / 4 | 7 / 2 | 0 / 0 |

**YOLO11n** ghép được 309/533 vị trí. Trong số các vị trí đã tìm ra, 282 cặp đúng lớp. Tỷ lệ phân loại có điều kiện cao không bù được 224 vị trí chưa ghép. Trong hàng G1, 212 cặp có cùng nhãn G1. Khi ghép riêng từng lớp, YOLO11n đạt 215 TP G1 vì thứ tự cạnh tranh giữa các khung thay đổi. Xem [ma trận theo mô hình](../deliverables/v3/baseline_confusion.png).

| Test | Lớp | Số khung | AP50 | AP50–95 | Precision | Recall | F1 | TP / FP / FN | Đúng lớp / vị trí đã ghép |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SSDLite320 | G1 Trống thật | 349 | 28,76% | 8,33% | 49,76% | 30,09% | 37,50% | 105 / 106 / 244 | 104/107 |
| SSDLite320 | G2 Hở giữa | 38 | 0,37% | 0,08% | 0,00% | 0,00% | 0,00% | 0 / 1 / 38 | 0/1 |
| SSDLite320 | G3 Hở trên | 146 | 7,32% | 1,81% | 16,76% | 19,86% | 18,18% | 29 / 144 / 117 | 29/29 |
| YOLO11n | G1 Trống thật | 349 | 64,00% | 27,64% | 65,95% | 61,60% | 63,70% | 215 / 111 / 134 | 212/231 |
| YOLO11n | G2 Hở giữa | 38 | 10,98% | 4,33% | 20,69% | 15,79% | 17,91% | 6 / 23 / 32 | 6/10 |
| YOLO11n | G3 Hở trên | 146 | 31,58% | 11,39% | 31,68% | 43,84% | 36,78% | 64 / 138 / 82 | 64/68 |
| YOLO11s | G1 Trống thật | 349 | 61,75% | 27,34% | 76,05% | 51,86% | 61,67% | 181 / 57 / 168 | 180/195 |
| YOLO11s | G2 Hở giữa | 38 | 10,39% | 3,20% | 14,29% | 2,63% | 4,44% | 1 / 6 / 37 | 1/4 |
| YOLO11s | G3 Hở trên | 146 | 30,06% | 10,96% | 43,18% | 39,04% | 41,01% | 57 / 75 / 89 | 57/60 |
| YOLO26n | G1 Trống thật | 349 | 60,16% | 26,22% | 62,38% | 57,02% | 59,58% | 199 / 120 / 150 | 198/209 |
| YOLO26n | G2 Hở giữa | 38 | 16,75% | 5,84% | 24,14% | 18,42% | 20,90% | 7 / 22 / 31 | 7/11 |
| YOLO26n | G3 Hở trên | 146 | 23,48% | 8,78% | 32,80% | 28,08% | 30,26% | 41 / 84 / 105 | 41/43 |

## Phân tích lỗi trên validation

| Mô hình | FN điểm thấp | FN sai lớp | FN biên | FN còn lại | FP trùng | FP sai lớp | FP biên | FP chưa ghép |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [SSDLite320](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/ssdlite/v3_analysis/analysis.json) | 277 | 2 | 41 | 267 | 22 | 3 | 184 | 299 |
| [YOLO11n](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/analysis.json) | 258 | 4 | 20 | 75 | 22 | 29 | 71 | 290 |
| [YOLO11s](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/yolo11s/v3_analysis/analysis.json) | 317 | 2 | 11 | 86 | 12 | 14 | 42 | 180 |
| [YOLO26n](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/yolo26n/v3_analysis/analysis.json) | 293 | 1 | 17 | 97 | 56 | 24 | 47 | 215 |

Mỗi FN được tính một lần, ưu tiên dự đoán đúng dưới ngưỡng, rồi sai lớp, cùng lớp nhưng IoU từ 0,10 đến dưới 0,50 và cuối cùng là bỏ sót. FP ưu tiên khung trùng. Cùng một ca có thể tạo cả FP và FN. Các ảnh sau đặt nhãn và dự đoán cạnh nhau.

[Chưa ghép · P001](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/overlays/unmatched.png) · [Điểm thấp · P001](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/overlays/low_score.png) · [Bỏ sót · P001](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/overlays/miss.png) · [Sai biên · P079](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/overlays/boundary.png) · [Nhầm lớp · P083](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/overlays/wrong_class.png) · [Dự đoán trùng · P087](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/overlays/duplicate.png)

Với YOLO11n, 258/357 FN có dự đoán đúng nhưng điểm dưới ngưỡng. Hạ ngưỡng có thể kéo theo báo nhầm, nên ngưỡng từ validation vẫn được giữ nguyên. G1 hẹp đạt 128/216 trên validation, G1 rộng hơn đạt 178/211. Lớp G2 có 43 khung chuẩn nhưng chỉ 12 vị trí được ghép và 7 cặp đúng lớp. Khi ghép riêng theo lớp, có 10 TP và 17 ca đúng dưới ngưỡng. Đây là hai phép ghép khác nhau.

Chênh lệch mAP50–95 giữa train và validation của YOLO11n là 20,42 điểm phần trăm. Đây là dấu hiệu khả năng khái quát còn hạn chế. Dữ liệu G2 ít, khe hẹp khó định vị, ngưỡng tin cậy và bất đồng khi gắn nhãn đều đáng lưu ý. Các lượt này chưa tách được đóng góp nhân quả của riêng chất lượng nhãn.

Trên test, YOLO11s có F1 cao hơn YOLO11n khoảng 0,23 điểm phần trăm và giảm 54 báo nhầm G1, đồng thời bỏ sót thêm 34 G1. YOLO26n tìm đúng 7/38 G2, cao nhất trong bốn cấu hình nhưng vẫn bỏ sót 31. Với một seed và ít G2, chênh một vài khung chưa chứng minh khác biệt ổn định.

### Vùng không đủ bằng chứng

Ở validation có 472 vùng chưa rõ, test có 218. Loại toàn bộ dự đoán trên ảnh không chấm. Trên các ảnh còn lại, bỏ dự đoán khi ít nhất 50% diện tích dự đoán nằm trong một vùng bỏ qua và không khớp vị trí có nhãn tại IoU 0,50. Nhầm lớp và dự đoán trùng gần nhãn thật vẫn được xét. Các số bên dưới là số khung ở ngưỡng vận hành.

| Mô hình | Val tổng dự đoán bỏ qua | Trong đó trên ảnh bỏ qua (val) | Test tổng dự đoán bỏ qua | Trong đó trên ảnh bỏ qua (test) |
| --- | ---: | ---: | ---: | ---: |
| SSDLite320 | 72 | 23 | 35 | 8 |
| YOLO11n | 183 | 31 | 106 | 10 |
| YOLO11s | 117 | 13 | 77 | 5 |
| YOLO26n | 133 | 22 | 83 | 4 |

## Tốc độ trên cùng GPU

| Mô hình | Triệu tham số | GFLOPs | Mô hình median / p90 (ms) | Đọc ảnh đến khung median / p90 (ms) | Chênh median toàn trình (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| [SSDLite320](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/latency_4q6gti9w/results.json) | 2,23 | 0,82 | 17,54 / 20,37 | 20,11 / 23,04 | Mốc |
| [YOLO11n](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/latency_6fecyps_/results.json) | 2,59 | 6,37 | 7,18 / 7,48 | 11,05 / 11,46 | -9,06 |
| [YOLO11s](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/latency_9a5lmnsu/results.json) | 9,43 | 21,42 | 7,15 / 11,95 | 10,87 / 15,56 | -9,24 |
| [YOLO26n](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/latency_p0g3cixq/results.json) | 2,50 | 5,74 | 7,77 / 14,31 | 11,80 / 18,24 | -8,31 |

Cùng 40 ảnh validation theo thứ tự seed 42, làm nóng hai lần trên năm ảnh đầu, một lần đo mỗi ảnh, batch 1, FP32, đồng bộ GPU. Ưu tiên thời gian từ đọc JPEG đến khung trên CPU vì SSDLite tính đổi cỡ và chuẩn hóa bên trong mô hình, YOLO chuẩn bị đầu vào riêng. Thời gian hiển thị mỗi lượt web có phạm vi khác. FLOPs đo bằng torch.utils.flop_counter.FlopCounterMode trên CPU, trước khi fuse, một MAC bằng hai FLOPs, chỉ tính toán tử được hỗ trợ.

## Bằng chứng và giới hạn

| Thư mục chạy | Cấu hình và nguồn pretrained | Dự đoán val | Dự đoán test | PR và F1 val | Kích thước val | Train gốc |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [SSDLite320](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/) | [Cấu hình](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/configuration.json) | [Val](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/ssdlite/validation_predictions.json) | [Test](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/test/ssdlite_predictions.json) | [Đường cong](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/ssdlite/v3_analysis/pr_f1.png) | [Kích thước](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/ssdlite/sizes_validation.json) | [Train](../outputs/train/v3_D_ssdlite_policenta_void_3class_v3_train_20261212T221753Z_7o7ov8df/ssdlite/train_evaluation.json) |
| [YOLO11n](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/) | [Cấu hình](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/configuration.json) | [Val](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/validation_predictions.json) | [Test](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/test/yolo11n_predictions.json) | [Đường cong](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/v3_analysis/pr_f1.png) | [Kích thước](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/sizes_validation.json) | [Train](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_train_20261212T222637Z_mnycczmg/yolo11n/train_evaluation.json) |
| [YOLO11s](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/) | [Cấu hình](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/configuration.json) | [Val](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/yolo11s/validation_predictions.json) | [Test](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/test/yolo11s_predictions.json) | [Đường cong](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/yolo11s/v3_analysis/pr_f1.png) | [Kích thước](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/yolo11s/sizes_validation.json) | [Train](../outputs/train/v3_D_yolo11s_policenta_void_3class_v3_train_20261212T224225Z_7fr0qk43/yolo11s/train_evaluation.json) |
| [YOLO26n](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/) | [Cấu hình](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/configuration.json) | [Val](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/yolo26n/validation_predictions.json) | [Test](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/test/yolo26n_predictions.json) | [Đường cong](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/yolo26n/v3_analysis/pr_f1.png) | [Kích thước](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/yolo26n/sizes_validation.json) | [Train](../outputs/train/v3_D_yolo26n_policenta_void_3class_v3_train_20261212T230000Z_yg64_bf7/yolo26n/train_evaluation.json) |

[Bảng điểm CSV](../deliverables/v3/scores.csv) · [Kết quả gốc](../deliverables/v3/raw_data.json) · [Biểu đồ và tệp nguồn](../deliverables/v3/) · [Mã băm](../deliverables/v3/metadata.json) · [Kịch bản 60 giây và kiểm thử web](WEB_DEMO.md)

Các nhãn được tác nhân AI rà trên Void nguồn. Lượt kiểm tra lặp có chủ đích đồng ý 396/583, riêng G2 chỉ 9/23 theo nhãn ban đầu. Đã xem lại toàn bộ 187 bất đồng, sửa 121 quyết định. Vẫn cần thẩm định độc lập của con người. Ngoài phạm vi Void gốc, một số khoảng trống thật có thể không có nhãn và bị tính là báo nhầm.

Test là tập tùy chỉnh đã dùng ở V2. Việc giảm còn ba lớp, đổi định nghĩa và thay vùng bỏ qua khiến mAP V2 và V3 không thể dùng trực tiếp để kết luận mức cải thiện. Kết quả trên Policenta chưa xác lập hiệu quả tại cửa hàng PS MART. Ảnh 416 × 416, chỉ một seed và ít G2 là những giới hạn chính. Mô hình chưa xác định được tồn kho hay sản phẩm bị đặt sai vị trí.
