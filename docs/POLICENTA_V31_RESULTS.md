# Policenta V3.1 · Kết quả và giới hạn

**Chỉ hai trong bốn mô hình tăng mAP50–95 trên test.** YOLO11s tăng nhiều nhất, 1,03 điểm phần trăm. YOLO26n là cấu hình duy nhất tăng cả mAP50–95 và F1 micro. YOLO11n giảm 28 báo nhầm G1 nhưng bỏ sót thêm 20 G1. Chưa có bằng chứng mức cải thiện nhỏ trên validation lặp lại ổn định khi đổi seed và mô hình.

[Mở đối chứng trên web](http://127.0.0.1:8765/?training=v31#doi-chung) · [12 trang biểu đồ](../deliverables/v31/baseline_report.pdf) · [Chỉ số từng lớp](../deliverables/v31/metrics.csv) · [Phân tích thí nghiệm](POLICENTA_V31_TRIALS.md) · [Sổ lệnh](POLICENTA_V31_RUNBOOK.md)

## 1. Đối chiếu với kết quả V3 đã công bố

Cả hai bản dùng duy nhất [Policenta V3 đã khóa](../data/processed/policenta_void_3class_v3/lock.json) từ Policenta v15. V3.1 thay đổi quy trình huấn luyện. Không thêm Void, không sửa lớp, khung hay tập ảnh. Trong 1.045 ảnh, 54 ảnh liên quan test được cách ly. Trong 682/197/112 ảnh train/validation/test có 612/179/106 ảnh được học hoặc chấm. Phần còn lại bị bỏ qua toàn ảnh. Số khung tương ứng là 2.983/817/533. Các vùng bỏ qua cục bộ giữ nguyên.

[Khóa trước test](../outputs/experiments/policenta_v31_01/pretest_seal.json) chọn E2a và YOLO11n cho bản trình diễn theo validation. Cả bốn mô hình chính dùng seed 42. Chỉ chấm một lượt cho mỗi checkpoint đã đăng ký. [Kết quả test](../outputs/experiments/policenta_v31_01/results_lock.json) được đối chiếu với [V3](POLICENTA_V3_RESULTS.md). Tập test từng được dùng ở V2 và V3, nên kết quả này chỉ cho biết thay đổi trên cùng tập lịch sử. Cần dữ liệu độc lập để kết luận cho cửa hàng mới.

| Mô hình | V3 mAP50–95 | V3.1 mAP50–95 | Δ điểm % | V3 F1 | V3.1 F1 | Δ điểm % |
|---|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 3,41% | 2,97% | -0,44 | 29,19% | 22,66% | -6,53 |
| YOLO11n | 14,45% | 14,14% | -0,31 | 52,29% | 51,23% | -1,06 |
| YOLO11s | 13,83% | 14,86% | +1,03 | 52,53% | 52,18% | -0,34 |
| YOLO26n | 13,61% | 13,82% | +0,21 | 49,11% | 50,44% | +1,33 |

Chênh lệch tính trên số chưa làm tròn. mAP50–95 trung bình AP theo lớp và 10 mức IoU từ 0,50 đến 0,95, sử dụng xếp hạng ứng viên trước khi lọc ở ngưỡng vận hành. Không thể diễn giải thành phần trăm ảnh nhận diện đúng. F1 micro gộp các khung của cả ba lớp. Chỉ tiêu này phụ thuộc ngưỡng, mỗi mô hình chọn một ngưỡng chung trên validation. Vì vậy YOLO11s có thể tăng mAP và giảm F1 trong cùng một lần so sánh.

### Tại ngưỡng đã khóa của V3.1

| Mô hình | Ngưỡng | mAP50 | Precision | Recall | TP | FP | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 0,257148 | 10,25% | 32,97% | 17,26% | 92 | 187 | 441 |
| YOLO11n | 0,319761 | 33,92% | 56,43% | 46,90% | 250 | 193 | 283 |
| YOLO11s | 0,247446 | 36,11% | 55,37% | 49,34% | 263 | 212 | 270 |
| YOLO26n | 0,237715 | 33,94% | 52,65% | 48,41% | 258 | 232 | 275 |

Các ngưỡng trong bảng chỉ làm tròn để đọc. Bộ chấm và web dùng độ chính xác đầy đủ. TP là dự đoán ghép đúng lớp và khung ở IoU ≥ 0,50. FP là dự đoán còn lại sau xử lý vùng bỏ qua. FN là khung tham chiếu chưa được tìm thấy. Mỗi hàng có TP + FN = 533. Precision = TP / (TP + FP), Recall = TP / (TP + FN). Chỉ số không có mẫu số được giữ ở trạng thái chưa xác định.

## 2. Người kiểm tra kệ nhận được gì?

Mỗi ô đi theo thứ tự V3 → V3.1. Chỉ **G1 Trống thật** gợi ý kiểm tra kệ. Hẹp nghĩa là cạnh ngắn dưới 32 px khi quy cạnh dài ảnh về 640 px. Cùng định nghĩa được áp dụng cho SSDLite320 dù đầu vào của mô hình là 320 px.

| Mô hình | G1 đúng / 349 | FP G1 | FN G1 | Hẹp đúng / 201 | Rộng đúng / 148 | G2 đúng / 38 | G3 đúng / 146 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 105 → 74 | 106 → 64 | 244 → 275 | 30 → 22 | 75 → 52 | 0 → 0 | 29 → 18 |
| YOLO11n | 215 → 195 | 111 → 83 | 134 → 154 | 108 → 97 | 107 → 98 | 6 → 5 | 64 → 50 |
| YOLO11s | 181 → 206 | 57 → 97 | 168 → 143 | 89 → 105 | 92 → 101 | 1 → 1 | 57 → 56 |
| YOLO26n | 199 → 210 | 120 → 128 | 150 → 139 | 102 → 108 | 97 → 102 | 7 → 1 | 41 → 47 |

- **YOLO11n** tìm 97/201 khe hẹp (48,26%) và 98/148 vùng rộng (66,22%). Trong 278 cảnh báo G1, có 195 cảnh báo khớp nhãn (70,14%). Giảm báo nhầm đi kèm giảm Recall. Chưa thể xác định cách đánh đổi tốt nhất khi chưa có chi phí kiểm tra thực tế.
- **YOLO11s** tìm thêm 16 khe hẹp và 9 vùng rộng, đồng thời tăng 40 cảnh báo nhầm G1. **YOLO26n** tìm 108/201 khe hẹp, bằng số khe YOLO11n V3 tìm được. YOLO26n V3.1 phát 128 cảnh báo nhầm G1, cao nhất trong bốn cấu hình mới.
- **G2 Hở giữa** vẫn yếu. YOLO11n đạt cao nhất về số G2 đúng với 5/38 (13,16%). SSDLite có 0 dự đoán G2 qua ngưỡng được chấm, nên Precision G2 chưa xác định, Recall bằng 0. G2 có 145/2.983 khung train và đều hẹp. Đây là một yếu tố cần nghiên cứu thêm. Các kết quả chưa tách riêng ảnh hưởng của tần suất, kích thước và chất lượng nhãn.
- **G3 Hở trên** có tối đa 56/146 khung đúng ở V3.1. G2 và G3 không tự phát cảnh báo bổ sung hàng. Không có ảnh âm toàn cảnh đã được người rà xác nhận nên chưa thể đo tỷ lệ báo nhầm trên kệ hoàn toàn không có mục tiêu. Thiếu dự đoán không chứng minh kệ đầy. Khung G1 không xác định SKU hay số lượng tồn.

## 3. Đối chứng huấn luyện và học quá khớp

SSDLite320–MobileNetV3 Large là mốc so sánh giữa các cấu hình detector. E0 là mốc huấn luyện lại từng mô hình theo quy trình cũ. E2a tăng dần tốc độ học trong ba epoch đầu. Tất cả bắt đầu từ trọng số pretrained tương ứng. AdamW, FP32, batch 4, 612 lượt ảnh mỗi epoch, 153 cập nhật, 30 epoch thực và 4.590 cập nhật mỗi lượt. Các YOLO dùng 640 px. Xem [tham số, lịch học, lý do loại từng nhánh và 5 phần validation](POLICENTA_V31_TRIALS.md).

| Mô hình | Epoch chọn / 30 | mAP train | mAP val | Chênh lệch (điểm %) | Fit (phút) | Đỉnh VRAM (MiB) | Checkpoint (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 19 | 6,38% | 4,88% | +1,49 | 8,8 | 408,4 | 8,8 |
| YOLO11n | 25 | 38,02% | 16,73% | +21,29 | 18,0 | 1599,2 | 5,2 |
| YOLO11s | 19 | 28,17% | 16,32% | +11,85 | 17,6 | 4040,2 | 18,3 |
| YOLO26n | 21 | 37,34% | 15,14% | +22,19 | 19,9 | 1703,4 | 5,1 |

Bảng dùng mAP50–95 sau khi nạp lại checkpoint và chấm một lượt trên ảnh gốc đủ điều kiện. Thời gian fit là thời gian huấn luyện của bốn lượt E2a seed 42. Tổng 19 lượt hoàn chỉnh mất khoảng 319,2 phút trong vòng huấn luyện. [Nhật ký epoch](../deliverables/v31/learning.csv) chứa LR và loss đo thực. Chỉ đọc xu hướng loss trong cùng cấu hình vì thành phần và chuẩn hóa khác nhau.

Trên YOLO11n, ba cặp seed 42/43/44 cho mức tăng mAP validation trung bình **0,052 điểm** với độ lệch chuẩn mẫu của chênh lệch **0,444 điểm**. Hai cặp tăng. Recall G1 hẹp trung bình tăng 0,617 điểm ở giới hạn 184 FP G1 trên 179 ảnh validation. Đây là ngưỡng phụ dành cho phân tích. Chênh train − validation trung bình lại tăng từ 17,76 lên 22,79 điểm. E2a qua tiêu chí sàng lọc nhưng chưa cho thấy giảm học quá khớp. Cũng cần xét độ khác biệt cảnh giữa các tập.

[Bộ chấm mới](../outputs/experiments/policenta_v31_01/regression.json) tái lập số đo từ dự đoán validation đã lưu của cả bốn mô hình V3 với dung sai số thực bằng 0. E0 YOLO11n khớp điểm cũ. E0 SSDLite đạt 4,57% so với 4,81% ở lượt V3 lịch sử, dù cùng cấu hình và thứ tự mẫu. Nhật ký huấn luyện khác từ epoch đầu. Chưa xác định được nguyên nhân sai khác số học. Do đó phép so tác dụng của warmup dùng E0 mới làm đối chứng.

## 4. Phần nào làm mất điểm?

Đây là lỗi **validation** trên 817 khung, tách khỏi bảng test. Bộ ghép duyệt dự đoán theo điểm giảm dần, ghép một–một và loại dự đoán bị bỏ qua theo quy tắc V3. [Mã phân tích](../src/psmart/v3_analysis.py) gán từng FP hoặc FN cho lý do đầu tiên phù hợp. Lỗi biên có IoU từ 0,10 đến dưới 0,50 với khung cùng lớp.

| Mô hình | FP tổng | FP trùng | FP sai lớp | FP biên | FP khác | FN tổng | FN điểm thấp | FN sai lớp | FN biên | FN còn lại |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 303 | 10 | 2 | 109 | 182 | 629 | 280 | 2 | 28 | 319 |
| YOLO11n | 288 | 14 | 21 | 61 | 192 | 400 | 319 | 6 | 14 | 61 |
| YOLO11s | 298 | 17 | 23 | 47 | 211 | 386 | 276 | 5 | 15 | 90 |
| YOLO26n | 337 | 72 | 18 | 50 | 197 | 396 | 277 | 1 | 20 | 98 |

- Thứ tự cho FP là khung trùng, nhầm lớp ở IoU ≥ 0,50, lệch biên, rồi dự đoán không ghép được. Nhóm cuối có thể bao gồm báo nhầm trên nền. Chưa đủ căn cứ kết luận mọi vùng như vậy đều không có khoảng trống.
- Thứ tự cho FN là có dự đoán đúng dưới ngưỡng, ghép đúng vị trí nhưng sai lớp, lệch biên, rồi còn lại không có ứng viên phù hợp. Một sự cố có thể tạo cả một FP và một FN. Các cột con cộng đúng từng tổng FP và FN riêng.
- Với YOLO11n, 319/400 FN (79,75%) có dự đoán khớp dưới ngưỡng. Hạ ngưỡng làm tăng số ứng viên sai. Với YOLO26n, có 72/337 FP do trùng khung. Đây là các quan sát trên nhãn hiện có, chưa chứng minh dữ liệu là nguyên nhân chính.

### Ngưỡng lấy ứng viên 0,001 so với ngưỡng F1 trên validation

| Mô hình | P ứng viên | R ứng viên | P tại ngưỡng chung | R tại ngưỡng chung |
|---|---:|---:|---:|---:|
| YOLO11n | 4,91% | 90,09% | 59,15% | 51,04% |
| YOLO11s | 4,90% | 86,54% | 59,12% | 52,75% |
| YOLO26n | 5,81% | 85,43% | 55,54% | 51,53% |

[Đường Precision–Recall và F1 của YOLO11n](../deliverables/v31/validation/yolo11n/pr_f1.png) · [Điểm từng ngưỡng](../deliverables/v31/validation/yolo11n/thresholds.csv) · [Lỗi từng mô hình](../deliverables/v31/errors.csv) · [Kích thước khung](../deliverables/v31/sizes.csv)

Ba ví dụ từ validation YOLO11n cho thấy các cách một khung bị chấm sai. Nét đậm chỉ khung đang phân tích và gạch chéo là vùng bỏ qua.

- [P077 · lệch biên](../deliverables/v31/validation/yolo11n/overlays/boundary.png) có nhãn G1 số 1. Dự đoán G1 đạt 0,655 nhưng IoU chỉ 0,481.
- [P001 · dưới ngưỡng](../deliverables/v31/validation/yolo11n/overlays/low_score.png) có nhãn G3 số 4. Dự đoán G3 có IoU 0,622 nhưng điểm 0,240 thấp hơn ngưỡng 0,320.
- [P083 · nhầm lớp](../deliverables/v31/validation/yolo11n/overlays/wrong_class.png) có nhãn G1 số 3. Khung G3 dự đoán đạt 0,423 với IoU 0,575.

## 5. Chi phí mỗi ảnh và kiểm tra bàn giao

[Thời gian theo mili giây](../deliverables/v31/timing.csv) đo cùng 40 ảnh validation, cùng thứ tự trên RTX 4060 Laptop, batch 1, FP32, đồng bộ CUDA. Chạy nóng 5 ảnh đầu hai lần. P50 là trung vị và P95 là phân vị 95. Thời gian toàn bộ tính từ đọc JPEG tới khung trên CPU, chưa gồm tải ảnh qua mạng hay vẽ giao diện.

| Mô hình | Mạng P50 | Mạng P95 | JPEG → khung P50 | JPEG → khung P95 |
|---|---:|---:|---:|---:|
| SSDLite320 | 16,15 | 20,93 | 18,67 | 23,27 |
| YOLO11n | 6,98 | 7,31 | 10,77 | 11,44 |
| YOLO11s | 6,98 | 7,73 | 10,62 | 11,45 |
| YOLO26n | 7,41 | 8,69 | 11,20 | 12,61 |

**Khi bảo vệ đồ án**, dùng trang đối chứng V3.1 và giữ YOLO11n làm ví dụ chính vì được chọn trên validation trước khi chấm test. Cho xem V3 trên cùng một ảnh. Giải thích kết quả YOLO11s như một quan sát trên test. Không thay mô hình hoặc ngưỡng theo thứ hạng test.

- [132 kiểm thử đạt, không lỗi hay bỏ qua](../outputs/experiments/policenta_v31_01/full_suite_1797181121345665800.log). Đã xác minh lại 48.561 tệp bằng chứng V2/V3, các lượt huấn luyện và bốn đăng ký cuối. Đối chiếu [mã băm nguồn, biểu đồ và bảng](../deliverables/v31/metadata.json).
- [Kiểm tra web trên Chrome](../outputs/web_demo/policenta_v31/20261213165855006-study/audit.json) gồm hai phiên bản, tải ảnh, đổi mô hình, giữ riêng đánh dấu G1, sáu chủ đề baseline, đường học, loại lỗi, hai tập và xuất CSV. [Ảnh máy tính](../outputs/web_demo/policenta_v31/20261213165855006-study/1440-test.png) · [Khung nhìn 390 px](../outputs/web_demo/policenta_v31/20261213165855006-study/390-test.png). Đây là mô phỏng khung nhìn trên Chrome máy tính. Chưa kiểm tra một điện thoại vật lý.
- [Đối chiếu P087](../outputs/experiments/policenta_v31_01/P087_web_1797181142040070800.json) khớp ngưỡng, số khung và lớp cho cả tám tổ hợp phiên bản và mô hình. Ba YOLO khớp cả điểm lẫn tọa độ. SSDLite chênh tối đa 0,0875 px với V3 và 0,0129 px với V3.1. Chênh điểm tin cậy tuyệt đối dưới 0,000102. Suy luận web dùng một ảnh, validation SSDLite dùng batch 8. Chưa tách riêng nguyên nhân sai khác và chưa kiểm tra từng ảnh của cả tập qua web. Các bảng dùng kết quả đã lưu trước đó.
