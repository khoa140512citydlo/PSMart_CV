# Đối chứng huấn luyện Policenta V3.1

**Warmup 3 epoch (E2a) được chọn theo quy tắc đã đăng ký.** Trên YOLO11n, mAP50–95 validation trung bình ba seed tăng **0,052 điểm phần trăm**. Recall G1 hẹp tăng **0,617 điểm phần trăm** khi giới hạn số báo nhầm G1. Mức tăng nhỏ và đổi chiều ở một số seed. Chưa có bằng chứng E2a khắc phục được hiện tượng học quá khớp hay khó khăn của G2.

[Kế hoạch đã khóa](../outputs/experiments/policenta_v31_01/plan.json) · [Kết quả sàng lọc](../outputs/experiments/policenta_v31_01/screen.json) · [Quyết định từ ba seed](../outputs/experiments/policenta_v31_01/choice.json) · [Bảng dữ liệu](../deliverables/v31/study.json) · [Báo cáo đồ họa](../deliverables/v31/baseline_report.pdf)

## 1. Thiết kế và điều kiện đối chứng

Nguồn duy nhất là [Policenta v15, phiên bản dữ liệu V3](POLICENTA_V3_DATA.md). V3.1 thay đổi quy trình huấn luyện. Ảnh, dòng Void, biên khung, lớp, vùng bỏ qua và nhóm cảnh giữ nguyên. Train có 612/682 ảnh đủ điều kiện, chứa 1.755 G1, 145 G2 và 1.083 G3. Trong 197 ảnh validation có 179 ảnh được chấm, gồm 427 G1, 43 G2 và 347 G3. Các kết luận dưới đây chỉ dựa vào train và validation.

- Tổng cộng **19 lượt hoàn chỉnh**. Chín lượt YOLO11n seed 42, bốn lượt E0 và E2a trên seed 43 và 44, sáu lượt E0 và E2a trên ba kiến trúc còn lại. Lượt YOLO11n seed 42 được dùng lại trong bảng bốn mô hình.
- Mỗi lượt bắt đầu từ trọng số pretrained đã xác minh riêng của detector. Cùng RTX 4060 Laptop, FP32, AdamW, batch 4, không tích lũy gradient. Với 612 lượt ảnh mỗi epoch, 153 bước cập nhật và patience 15, cả 19 lượt đều hoàn thành đủ 30 epoch, tức 4.590 bước/lượt. Tổng thời gian trong hàm train là 319,2 phút, không tính chạy thử, kiểm tra ngoài vòng train hay phần E4 bị gián đoạn.
- [E4 được chạy lại từ đầu](../outputs/experiments/policenta_v31_01/replayed_e4.json) sau lần tạm dừng. Checkpoint dở chỉ giữ EMA FP16 và thiếu trạng thái ngẫu nhiên. Lịch lấy mẫu, số đo và nhật ký gradient của 15 epoch đầu khi chạy lại đều khớp. Chỉ lượt hoàn chỉnh được đưa vào phân tích.
- [Bộ chấm mới](../src/psmart/v31/metrics.py) đối chiếu đúng ngưỡng và bộ chỉ số validation đã lưu của cả bốn mô hình V3. [E0 YOLO11n seed 42](../outputs/experiments/policenta_v31_01/control.json) tái lập mAP50–95 validation của V3 với chênh lệch 0. E0 ở các detector khác là đối chứng huấn luyện mới cùng cấu hình gốc. Kết quả từng lượt có thể khác lần chạy lịch sử.

**Hai cách đọc điểm.** Chọn checkpoint theo mAP50–95 validation rồi nạp lại để đánh giá. AP dùng dãy ứng viên xếp theo điểm trước khi lọc ở ngưỡng vận hành. Bảng chính chọn một ngưỡng tối đa F1 micro ba lớp, IoU 0,50. Nếu hòa, chọn ngưỡng cao hơn. Bảng cảnh báo tách riêng G1, tối đa Recall G1 với không quá 184 FP trên 179 ảnh. Khi hòa, ưu tiên Recall G1 hẹp, ít FP hơn rồi ngưỡng cao hơn. Mốc 184 là số FP G1 của E0 YOLO11n seed 42. Đây là giới hạn để nghiên cứu, chưa được xác nhận là mức chấp nhận được trong cửa hàng.

## 2. Từng thay đổi trên YOLO11n, seed 42

Từng mã trong bảng dẫn đến tệp chọn checkpoint. Chênh lệch mAP tính theo điểm phần trăm từ giá trị chưa làm tròn. Mỗi lượt đơn thay một yếu tố so với E0. Chỉ E7 ghép các yếu tố đã đạt điều kiện riêng.

| Lượt | Thay đổi | Epoch chọn | mAP50–95 train | mAP50–95 val | Δ mAP val | F1 val | Ngưỡng F1 | G2 đúng / 43 | AP50–95 G2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [E0](../outputs/train/v31_E0_yolo11n_42_55s2_fk7/yolo11n/selection.json) | Mốc D | 28 | 36,83% | 16,411% | 0,000 | 54,47% | 0,22990 | 10 | 3,02% |
| [E1](../outputs/train/v31_E1_yolo11n_42_x_tuwaji/yolo11n/selection.json) | Duyệt đủ ảnh C | 30 | 29,78% | 15,995% | −0,417 | 55,03% | 0,30691 | 0 | 1,78% |
| [E2a](../outputs/train/v31_E2a_yolo11n_42_7fmpe32l/yolo11n/selection.json) | Warmup 3 epoch | 25 | 38,02% | 16,733% | +0,321 | 54,80% | 0,31976 | 7 | 4,14% |
| [E2b](../outputs/train/v31_E2b_yolo11n_42_x5jdah3r/yolo11n/selection.json) | Cosine | 26 | 32,28% | 16,363% | −0,048 | 54,25% | 0,32273 | 1 | 2,60% |
| [E3](../outputs/train/v31_E3_yolo11n_42_gulscv48/yolo11n/selection.json) | Thử lại biến đổi | 19 | 21,53% | 16,107% | −0,305 | 54,28% | 0,28589 | 0 | 1,40% |
| [E4](../outputs/train/v31_E4_yolo11n_42_icl7xt2q/yolo11n/selection.json) | Gấp đôi weight decay | 24 | 31,92% | 16,668% | +0,257 | 54,23% | 0,26996 | 2 | 2,98% |
| [E5](../outputs/train/v31_E5_yolo11n_42_ae7ixxj7/yolo11n/selection.json) | Tăng hệ số G2 | 19 | 26,70% | 16,596% | +0,185 | 54,28% | 0,31245 | 0 | 1,65% |
| [E6](../outputs/train/v31_E6_yolo11n_42_74b7g_ib/yolo11n/selection.json) | Giữ cỡ khe nhỏ | 24 | 34,59% | 16,108% | −0,303 | 55,34% | 0,29152 | 3 | 3,66% |
| [E7](../outputs/train/v31_E7_yolo11n_42__ev33pxu/yolo11n/selection.json) | E2a và E5 | 24 | 38,21% | 16,470% | +0,059 | 56,21% | 0,33017 | 3 | 3,60% |

### Độ bao phủ và biến đổi ảnh

Chính sách D lấy mẫu có lặp theo trọng số lớp hiếm. Mỗi epoch, một ảnh xuất hiện tối đa ba lần và một nhóm có n ảnh được lấy tối đa n + 2 lượt. Trọng số ảnh là giá trị lớn nhất của căn bậc hai tỷ số tần suất lớp phổ biến nhất trên tần suất lớp hiện diện, tính theo số ảnh và giới hạn ở 3. Chính sách C xáo trộn rồi duyệt đủ 612 ảnh đúng một lần. Cả hai dùng biến đổi nhẹ ở train. Độ sáng ±15%, tương phản ±10%, xoay ±3°, tịnh tiến ±5%, thay đổi tỷ lệ ±10%, xác suất lật ngang 50%. Nếu khung giám sát hoặc vùng bỏ qua mất trên 10% diện tích, lượt biến đổi bị từ chối.

| Cấu hình | Ảnh khác nhau/epoch | Lượt khung G2 | Về ảnh gốc / 18.360 | Về ảnh gốc khi có G2 | Tỷ lệ khi có G2 |
|---|---:|---:|---:|---:|---:|
| E0 | 385,73 | 7213 | 5140 | 1853/5000 | 37,06% |
| E1 | 612,00 | 4350 | 4890 | 1086/3000 | 36,20% |
| E3 | 385,73 | 7213 | 1511 | 674/5000 | 13,48% |
| E6 | 385,73 | 7213 | 6622 | 2436/5000 | 48,72% |

- **E1** tăng độ bao phủ nhưng số lượt khung G2 giảm từ 7.213 xuống 4.350. F1 tăng, mAP giảm và không có G2 đúng ở ngưỡng chung. So sánh này thay cả phân bố tần suất lớp lẫn độ bao phủ do dùng hai cách lấy mẫu.
- **E3** thử lại phép biến đổi hình học ở 50% rồi 25% biên độ ban đầu. Giảm được 3.629 lần phải quay về ảnh gốc. Recall G1 hẹp ở giới hạn báo nhầm tăng 4 khung nhưng mAP giảm. Số lần biến đổi thành công cao hơn chưa đủ để kết luận chất lượng nhận diện tăng.
- **E6** buộc hệ số tỷ lệ từ 1 trở lên nếu có khung hẹp. Số lần quay lại ảnh gốc tăng lên 6.622. F1 tăng lên 55,34% nhưng mAP giảm. Các lượt quay lại ảnh gốc vẫn tham gia huấn luyện.

### Tốc độ học và thành phần hàm mất mát

[Nhật ký E2a YOLO11n](../outputs/train/v31_E2a_yolo11n_42_7fmpe32l/yolo11n/optimizer.jsonl) và [E2a SSDLite320](../outputs/train/v31_E2a_ssdlite_42_2igmowqb/ssdlite/optimizer.jsonl) ghi LR từng nhóm ở từng bước. Bảng dùng **LR nhân 1.000**. Các nhóm tham số trong cùng lượt có LR bằng nhau ở cả 4.590 bước. Bước 459 kết thúc epoch 3, bước 460 bắt đầu epoch 4.

| Mô hình và lượt | Bước 1 | 153 | 306 | 459 | 460 | 4.590 |
|---|---:|---:|---:|---:|---:|---:|
| YOLO · E0 | 1,00000 | 1,00000 | 0,96700 | 0,93400 | 0,90100 | 0,04300 |
| YOLO · E2a | 0,00000 | 0,33115 | 0,64256 | 0,93197 | 0,90100 | 0,04300 |
| YOLO · E2b | 1,00000 | 1,00000 | 0,99729 | 0,98918 | 0,97577 | 0,01271 |
| SSDLite320 · E0 | 0,10000 | 0,10000 | 0,10000 | 0,10000 | 0,10000 | 0,10000 |
| SSDLite320 · E2a | 0,00000 | 0,03312 | 0,06645 | 0,09978 | 0,10000 | 0,10000 |

- **E2a** tăng LR từ 0 trong ba epoch đầu, kể cả nhóm bias. YOLO dùng LR gốc 0,001 với lịch giảm tuyến tính, SSDLite320 dùng 0,0001 cố định sau warmup. Hệ số AdamW β₁/β₂ tương ứng 0,937/0,999 và 0,9/0,999. **E2b** thay lịch YOLO bằng cosine, không warmup. Cùng hệ số cuối danh nghĩa 0,01 nhưng LR tại bước cuối thực tế khác nhau vì lịch chạy theo chỉ số epoch bắt đầu ở 0.
- **E4** tăng weight decay trên nhóm weight của YOLO11n từ 0,0005 lên 0,001. Nhóm bias và BatchNorm giữ 0. Chênh train và validation giảm từ 20,42 xuống 15,25 điểm, nhưng hụt 3 G1 hẹp trong bảng giới hạn báo nhầm.
- **E5** nhân 1,5 cho phần dương của BCE lớp G2. Có 0/43 G2 đúng tại ngưỡng F1 chung, AP50–95 G2 vẫn là 1,65% vì AP xét cả ứng viên dưới ngưỡng. Kết quả này chưa ủng hộ việc dùng trọng số 1,5 để cải thiện G2.

## 3. G1 hẹp và G1 rộng tại cùng giới hạn báo nhầm

Khe hẹp có cạnh ngắn dưới 32 px sau khi quy cạnh dài ảnh về 640 px. G1 rộng là phần còn lại, kể cả đúng 32 px. Có 216 G1 hẹp và 211 G1 rộng. Bảng dưới trình bày số đúng tại hai ngưỡng riêng biệt. Cột FP/ảnh tính trên toàn bộ 179 ảnh được chấm.

| Lượt | Hẹp ở ngưỡng F1 | Rộng ở ngưỡng F1 | Ngưỡng G1 | Hẹp / 216 | Rộng / 211 | Tổng / 427 | FP G1 | FP/ảnh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E0 | 128 | 178 | 0,22990 | 128 | 178 | 306 | 184 | 1,028 |
| E1 | 121 | 171 | 0,25153 | 131 | 176 | 307 | 177 | 0,989 |
| E2a | 121 | 170 | 0,26561 | 128 | 180 | 308 | 183 | 1,022 |
| E2b | 109 | 167 | 0,21791 | 127 | 170 | 297 | 184 | 1,028 |
| E3 | 121 | 166 | 0,23657 | 132 | 172 | 304 | 180 | 1,006 |
| E4 | 114 | 169 | 0,21635 | 125 | 174 | 299 | 172 | 0,961 |
| E5 | 131 | 161 | 0,24472 | 143 | 171 | 314 | 181 | 1,011 |
| E6 | 117 | 170 | 0,22548 | 128 | 175 | 303 | 183 | 1,022 |
| E7 | 108 | 178 | 0,21603 | 127 | 183 | 310 | 179 | 1,000 |

**Quyết định.** Mỗi thay đổi cần tăng mAP50–95 và tìm được ít nhất 128 G1 hẹp ở giới hạn báo nhầm. E2a và E5 đạt cả hai điều kiện. E5 tìm được nhiều G1 hẹp nhất, 143/216, nhưng G1 rộng giảm từ 178 xuống 171. [E7 ghép E2a và E5](../outputs/experiments/policenta_v31_01/combination.json) cho F1 cao nhất là 56,21%, song chỉ tìm được 127 G1 hẹp. Trong hai ứng viên đạt, E2a có mAP cao hơn nên được chọn để kiểm chứng. Khi mAP bằng nhau, quy tắc dự phòng xét Recall G1 hẹp ở ngưỡng chung, ít FP G1 hơn rồi thứ tự đã đăng ký.

## 4. Kiểm chứng theo cặp trên ba seed

Mỗi hàng so E0 với E2a trên cùng seed. F1 dùng ngưỡng chung. Hai cột G1 dùng giới hạn tối đa 184 FP. Mỗi cặp giữ thứ tự mẫu và biến đổi của seed đó.

| Seed | mAP50–95 E0 | mAP50–95 E2a | Δ mAP | F1 E0 → E2a | G1 hẹp E0 → E2a | G1 rộng E0 → E2a | FP G1 E0 → E2a |
|---|---:|---:|---:|---:|---:|---:|---:|
| 42 | 16,411% | 16,733% | +0,321 | 54,47% → 54,80% | 128 → 128 | 178 → 180 | 184 → 183 |
| 43 | 16,575% | 16,871% | +0,295 | 55,36% → 56,80% | 136 → 133 | 183 → 187 | 182 → 179 |
| 44 | 17,193% | 16,733% | −0,460 | 56,03% → 56,25% | 134 → 141 | 178 → 181 | 170 → 183 |

Trung bình và độ lệch chuẩn mẫu, theo đơn vị %. Cột chênh lệch dùng điểm phần trăm, lấy từng cặp E2a trừ E0 trước khi tính.

| Đại lượng | E0 | E2a | Chênh lệch theo cặp |
|---|---:|---:|---:|
| mAP50–95 | 16,727 ± 0,412 | 16,779 ± 0,080 | +0,052 ± 0,444 |
| F1 micro | 55,288 ± 0,784 | 55,951 ± 1,037 | +0,663 ± 0,677 |
| Recall G1 hẹp · giới hạn FP | 61,420 ± 1,927 | 62,037 ± 3,036 | +0,617 ± 2,376 |
| Recall G1 rộng · giới hạn FP | 85,150 ± 1,368 | 86,572 ± 1,794 | +1,422 ± 0,474 |
| Recall G1 · giới hạn FP | 73,146 ± 1,524 | 74,161 ± 1,773 | +1,015 ± 1,155 |
| Recall G2 · ngưỡng F1 | 11,628 ± 10,137 | 10,078 ± 5,371 | −1,550 ± 4,841 |

E2a tăng mAP ở 2/3 seed và đạt cả điều kiện trung bình mAP tăng lẫn Recall G1 hẹp trung bình không giảm. Seed 44 giảm 0,460 điểm mAP nhưng tìm thêm 7 khe hẹp. Seed 43 tăng mAP nhưng mất 3 khe hẹp. Với seed 42 đã tham gia sàng lọc và chỉ hai seed bổ sung, chưa thể coi mức tăng là ổn định. Ở ngưỡng chung, tổng số G2 đúng của ba lượt giảm từ 15 xuống 13, trên cùng 43 nhãn được dùng lại mỗi seed.

**Khả năng khái quát.** Trung bình mAP train YOLO11n tăng từ 34,49% lên 39,57%. Khoảng cách train − validation tăng từ 17,76 lên 22,79 điểm. Tiêu chí chọn E2a đã đạt, nhưng mục tiêu giảm chênh lệch train và validation chưa đạt. Cách đo train dùng mỗi ảnh gốc đủ điều kiện một lần, tắt biến đổi. Chênh lệch này cũng có thể phản ánh khác biệt cảnh.

## 5. Chuyển giao sang bốn mô hình

[Đối chiếu đầu vào](../outputs/experiments/policenta_v31_01/transfer.json) giữ cùng seed 42, thứ tự, hình học và khung bỏ qua. SSDLite320–MobileNetV3 Large dùng 320 px, weight decay 0,01, cố định thống kê BatchNorm và lấy mẫu âm khó. Ba YOLO dùng 640 px. YOLO11n và YOLO11s dùng NMS, YOLO26n dùng đầu ra end-to-end. Do tiền xử lý, LR, loss và hậu xử lý khác nhau, kết quả so sánh là của cấu hình hoàn chỉnh.

| Mô hình | Epoch chọn E0 → E2a | mAP E0 | mAP E2a | Δ mAP | F1 E0 → E2a | FP G1 | FN G1 | G2 đúng / 43 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 23 → 19 | 4,574% | 4,883% | +0,308 | 27,99% → 28,75% | 125 → 120 | 292 → 291 | 0 → 0 |
| YOLO11n | 28 → 25 | 16,411% | 16,733% | +0,321 | 54,47% → 54,80% | 184 → 139 | 121 → 136 | 10 → 7 |
| YOLO11s | 24 → 19 | 16,084% | 16,319% | +0,235 | 54,71% → 55,76% | 99 → 139 | 155 → 125 | 0 → 0 |
| YOLO26n | 25 → 21 | 15,485% | 15,145% | −0,340 | 52,17% → 53,46% | 165 → 173 | 144 → 130 | 4 → 1 |

Các cột FP, FN và G2 ở trên đều dùng ngưỡng chung riêng từng lượt. Bảng sau quay lại ngưỡng G1 riêng. Hai giá trị trong mỗi ô đi theo thứ tự E0 → E2a.

| Mô hình | G1 hẹp / 216 | G1 rộng / 211 | Tổng G1 / 427 | FP G1 | Recall G1 hẹp |
|---|---:|---:|---:|---:|---:|
| SSDLite320 | 48 → 45 | 104 → 116 | 152 → 161 | 168 → 180 | 22,22% → 20,83% |
| YOLO11n | 128 → 128 | 178 → 180 | 306 → 308 | 184 → 183 | 59,26% → 59,26% |
| YOLO11s | 131 → 138 | 174 → 174 | 305 → 312 | 183 → 176 | 60,65% → 63,89% |
| YOLO26n | 116 → 126 | 169 → 172 | 285 → 298 | 182 → 180 | 53,70% → 58,33% |

- mAP50–95 validation tăng ở ba cấu hình và giảm ở YOLO26n. F1 tăng ở cả bốn. YOLO11n dẫn đầu mAP với 16,733%. YOLO11s tìm được nhiều khe hẹp nhất trong bốn lượt E2a ở giới hạn báo nhầm, 138/216.
- Với YOLO11n ở ngưỡng F1 chung, E2a giảm 45 FP G1 nhưng tăng 15 FN. Với YOLO11s, FP tăng 40 và FN giảm 30. Cần chọn điểm vận hành theo chi phí kiểm tra thực địa. Mốc nghiên cứu 184 FP chưa đo được tỷ lệ báo nhầm trên kệ hoàn toàn không có mục tiêu.
- Các mô hình còn lại chỉ được so ở seed 42. Việc dùng chung công thức sau khi sàng lọc trên YOLO11n chưa chứng minh đây là công thức tối ưu cho từng kiến trúc.

## 6. Độ nhạy của ngưỡng trên năm phần validation

Chia 178 nhóm theo trường `sampling_group`, dùng `group_id` nếu thiếu. Xáo trộn cố định với seed 42 rồi chia luân phiên. Năm phần lần lượt có 34, 34, 35, 35 và 41 ảnh được chấm. Mỗi lượt dùng bốn phần để chọn ngưỡng, đo ở phần giữ lại, rồi cộng TP, FP, FN qua năm phần trước khi tính F1. Cách chung tối đa F1 micro, cách riêng tối đa F1 từng lớp. Cả hai dùng **cùng dự đoán đã lưu của E2a seed 42**.

| Mô hình | F1 chung | F1 riêng | Δ F1 | FP G1 chung → riêng | FN G1 chung → riêng | G2 đúng chung → riêng |
|---|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 28,22% | 31,71% | +3,488 | 117 → 222 | 293 → 246 | 0 → 0 |
| YOLO11n | 54,06% | 52,49% | −1,567 | 143 → 82 | 138 → 165 | 6 → 4 |
| YOLO11s | 55,49% | 50,12% | −5,375 | 138 → 117 | 127 → 140 | 0 → 19 |
| YOLO26n | 52,81% | 50,87% | −1,938 | 168 → 142 | 137 → 149 | 0 → 9 |

Chỉ SSDLite320 tăng F1 khi tách ngưỡng, nhưng báo nhầm G1 tăng 105 khung. YOLO11s tăng từ 0 lên 19 G2 đúng trong phép kiểm tra này, đồng thời F1 micro giảm 5,38 điểm. Các checkpoint đã được chọn bằng validation. Phép chia năm phần chỉ kiểm tra độ nhạy của ngưỡng trên dự đoán có sẵn, không huấn luyện lại. Bảng chính giữ ngưỡng chung.

[Biểu đồ đối chứng](../deliverables/v31/baseline_ablation.png) · [Dao động theo seed](../deliverables/v31/baseline_seeds.png) · [Đường học](../deliverables/v31/baseline_epochs.png) · [Mã cơ chế huấn luyện](../src/psmart/v31/engine.py) · [Mã chọn cấu hình](../src/psmart/v31/study.py)
