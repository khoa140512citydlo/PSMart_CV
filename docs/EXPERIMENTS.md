# Sổ thực nghiệm PS MART Shelf AI

## Policenta V3.1 · 13–14/12/2026

[Dữ liệu V3](../data/processed/policenta_void_3class_v3/lock.json) · [Đăng ký trước](../outputs/experiments/policenta_v31_01/plan.json) · [Chọn E2a](../outputs/experiments/policenta_v31_01/choice.json) · [Khóa trước test](../outputs/experiments/policenta_v31_01/pretest_seal.json) · [Kết quả](POLICENTA_V31_RESULTS.md) · [Thí nghiệm](POLICENTA_V31_TRIALS.md) · [Sổ lệnh](POLICENTA_V31_RUNBOOK.md)

19 lượt hoàn chỉnh, 30 epoch và 4.590 cập nhật mỗi lượt. Đối chứng E0 với E2a trên YOLO11n qua ba seed cho mức tăng mAP50–95 validation trung bình 0,052 điểm phần trăm, độ lệch chuẩn mẫu của chênh lệch 0,444 điểm. Bảng test dưới đây chỉ dùng seed 42. Giữ mô hình mặc định YOLO11n theo validation. Tập test từng được dùng trong V2 và V3.

| Mô hình | V3 mAP50–95 | V3.1 mAP50–95 | Δ điểm % | V3 F1 | V3.1 F1 | Δ điểm % |
|---|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 3,41% | 2,97% | -0,44 | 29,19% | 22,66% | -6,53 |
| YOLO11n | 14,45% | 14,14% | -0,31 | 52,29% | 51,23% | -1,06 |
| YOLO11s | 13,83% | 14,86% | +1,03 | 52,53% | 52,18% | -0,34 |
| YOLO26n | 13,61% | 13,82% | +0,21 | 49,11% | 50,44% | +1,33 |

[Biểu đồ](../deliverables/v31/baseline_report.pdf) · [Bảng đầy đủ](../deliverables/v31/study.json) · [So sánh từng thay đổi](../deliverables/v31/ablations.csv) · [So sánh seed](../deliverables/v31/seeds.csv) · [Số đo bốn mô hình](../deliverables/v31/detectors.csv) · [Mã nguồn V3.1](../src/psmart/v31/)

---

## Kết quả ngày 13/12/2026 · V3, seed 42

Cùng chính sách D, batch 4, FP32, 30 epoch và 4.590 bước cập nhật mỗi lượt. [Ngân sách trước thử nghiệm](../outputs/experiments/policenta_v3_01/plan.json) · [Lựa chọn trước test](../outputs/experiments/policenta_v3_01/pretest_seal.json) · [Bảng số liệu](../deliverables/v3/scores.csv) · [Báo cáo](../deliverables/v3/baseline_report.pdf)

| Mô hình | mAP50–95 validation | mAP50–95 test | F1 test | G1 hẹp đúng / 201 test | FP G1 test |
|---|---:|---:|---:|---:|---:|
| SSDLite320 | 4,81% | 3,41% | 29,19% | 30 | 106 |
| YOLO11n | 16,41% | 14,45% | 52,29% | 108 | 111 |
| YOLO11s | 16,08% | 13,83% | 52,53% | 89 | 57 |
| YOLO26n | 15,48% | 13,61% | 49,11% | 102 | 120 |

Mô hình mặc định YOLO11n được chọn trên validation. Bốn mô hình được chấm cùng 106/112 ảnh có nhãn hợp lệ. Dữ liệu test đã được dùng trong V2. Khác biệt số lớp, định nghĩa và vùng bỏ qua khiến điểm V2/V3 không so sánh trực tiếp được.

[Dữ liệu và cách gắn nhãn](POLICENTA_V3_DATA.md) · [Thử nghiệm A–D](POLICENTA_V3_TRIALS.md) · [Bảng điểm và phân tích lỗi](POLICENTA_V3_RESULTS.md) · [Lệnh tái kiểm tra](POLICENTA_V3_RUNBOOK.md)

---

## Hồ sơ lịch sử V2 và các phiên bản trước

Các mô tả và số đo từ đây trở xuống phản ánh trạng thái tại thời điểm ghi nhận. Dùng hướng dẫn V3 ở đầu trang cho phiên bản hiện tại.

Lượt so sánh hiện tại dùng `policenta_void_g1_g5_v2` gồm 682 train, 197 validation và 112 test. `policenta_void_approved_v1` là mốc nhãn G1. [Hồ sơ năm lớp](../data/processed/policenta_void_g1_g5_v2/dataset_card.md) · [Hồ sơ G1](../data/processed/policenta_void_approved_v1/dataset_card.md)

## So sánh chính thức trên Policenta G1–G5

Ngày 12/12/2026, ba mô hình hoàn thành huấn luyện và chấm test với cùng phiên bản nhãn. Cấu hình dùng seed 42, batch 4, tối đa 30 epoch và patience 12. Checkpoint và ngưỡng được chọn trên validation trước khi chấm 112 ảnh test, trong đó một ảnh được đánh dấu bỏ qua toàn ảnh. Tập test có 702 khung chuẩn, gồm 147 khung G1 hẹp. [Cấu hình](../outputs/train/prompt6a_policenta_void_g1_g5_v2_train_20261212T000052Z_kuhop1lm/configuration.json) · [Kết quả validation](../outputs/train/prompt6a_policenta_void_g1_g5_v2_train_20261212T000052Z_kuhop1lm/validation_results.json) · [Kết quả test](../outputs/train/prompt6a_policenta_void_g1_g5_v2_train_20261212T000052Z_kuhop1lm/test/results.json)

| Mô hình | Epoch đã chạy | Epoch giữ | mAP50–95 validation | mAP50–95 test | F1 test | Recall G1 test | G1 hẹp tìm đúng | Báo nhầm G1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SSDLite320 | 19 | 7 | 1,66% | 1,19% | 14,57% | 16,10% | 10/147 | 54 |
| YOLO11n | 21 | 9 | 9,18% | 8,38% | 41,47% | 53,42% | 68/147 | 100 |
| YOLO11s | 23 | 11 | 9,07% | 8,47% | 40,71% | 48,63% | 58/147 | 75 |
| YOLO26n | 22 | 10 | 8,86% | 8,50% | 39,39% | 52,40% | 63/147 | 108 |

Ngày 13/12/2026, lượt YOLO26n bổ sung dừng sau 12 epoch không vượt mốc epoch 10. Ngưỡng micro F1 trên validation là 0,172694. YOLO11n giữ vai trò mặc định theo mAP50–95 và F1 validation, lần lượt 9,18% và 41,56% so với 8,86% và 38,96% của YOLO26n. [Validation YOLO26n](../outputs/train/yolo26n_policenta_void_g1_g5_v2_train_20261212T194922Z_2rmn4lh5/validation_results.json) · [Test YOLO26n](../outputs/train/yolo26n_policenta_void_g1_g5_v2_train_20261212T194922Z_2rmn4lh5/test/results.json)

Trên test, YOLO26n tìm đúng 153/292 khung G1, bỏ sót 139 và báo nhầm 108. So với YOLO11n, mAP50–95 tăng 0,12 điểm phần trăm, F1 giảm 2,08 điểm, tìm đúng ít hơn 5 khe hẹp và báo nhầm G1 thêm 8 lần. Chênh lệch mAP nhỏ ở một seed chưa đủ để kết luận mô hình mới hơn tốt hơn. [Biểu đồ tổng quan](../deliverables/yolo26n/baseline_comparison.png) · [Sáu biểu đồ bốn mô hình](../deliverables/yolo26n/baseline_report.pdf) · [Nguồn và mã băm](../deliverables/yolo26n/metadata.json)

### Đo lại cả bốn trong cùng phiên ngày 13/12/2026

Chạy tuần tự trên RTX 4060 Laptop, cùng 40 mã ảnh validation, FP32, batch 1, seed 42, cùng quy trình làm nóng. Báo cáo bốn mô hình dùng bảng này. Số đo thay đổi giữa các phiên, đặc biệt ở p90. YOLO26n có trung vị thấp nhất và p90 cao nhất trong lượt này. [Ba mô hình ban đầu](../outputs/train/prompt6a_policenta_void_g1_g5_v2_train_20261212T000052Z_kuhop1lm/latency_90bmmivl/results.json) · [YOLO26n](../outputs/train/yolo26n_policenta_void_g1_g5_v2_train_20261212T194922Z_2rmn4lh5/latency_2vkhgdoj/results.json)

| Mô hình | Suy luận trung vị (ms) | Suy luận p90 (ms) | Từ tệp đến khung trung vị (ms) | Từ tệp đến khung p90 (ms) |
|---|---:|---:|---:|---:|
| SSDLite320 | 21,89 | 22,89 | 25,22 | 26,38 |
| YOLO11n | 16,93 | 28,64 | 26,42 | 37,56 |
| YOLO11s | 15,57 | 21,79 | 22,66 | 31,44 |
| YOLO26n | 11,08 | 34,63 | 16,99 | 47,75 |

### Lượt gốc ngày 12/12/2026

[Biểu đồ tổng quan ba mô hình](../deliverables/baseline_comparison.png) · [Bộ biểu đồ PDF gốc](../deliverables/baseline_report.pdf)

Đo thời gian xử lý trên cùng 40 ảnh validation, seed 42, batch 1, FP32 và RTX 4060. Mỗi mô hình làm nóng trên cùng năm ảnh, lặp hai lượt. Thời gian từ tệp ảnh đến khung dự đoán đo trong tiến trình đánh giá cục bộ. [Số đo và danh sách ảnh](../outputs/train/prompt6a_policenta_void_g1_g5_v2_train_20261212T000052Z_kuhop1lm/latency_dm4kbadm/results.json)

| Mô hình | Suy luận trung vị (ms) | Suy luận p90 (ms) | Từ tệp đến khung trung vị (ms) | Từ tệp đến khung p90 (ms) |
|---|---:|---:|---:|---:|
| SSDLite320 | 15,42 | 21,96 | 17,84 | 25,00 |
| YOLO11n | 6,52 | 6,86 | 10,63 | 11,15 |
| YOLO11s | 6,79 | 7,06 | 11,05 | 11,54 |

### Mở rộng với YOLO26n

Ngày 13/12/2026, chọn YOLO26n để đối chiếu thế hệ YOLO với YOLO11n ở 640 px. Giữ bộ Policenta G1–G5, seed 42, batch 4, AdamW, tốc độ học ban đầu 0,001, FP32, letterbox cố định, tắt tăng cường dữ liệu, tối đa 30 epoch và patience 12 như hai lượt YOLO11. [Trọng số COCO do Ultralytics phát hành](https://huggingface.co/Ultralytics/YOLO26/blob/45588070f19053475015dd860367c7780dd34b2a/yolo26n.pt) được kiểm tra SHA-256 theo [sổ checkpoint](../models/pretrained/checkpoints.json).

Hai nhánh gán nhãn của YOLO26n cùng bỏ qua loss phân loại nền ở vùng chưa rõ và giữ mục tiêu có nhãn. Suy luận dùng đầu ra one-to-one, giữ tối đa 100 dự đoán mỗi ảnh theo cơ chế gốc. Cột `dfl_loss` là tên trường chung trong log Ultralytics 8.4.40. Với YOLO26n, thành phần này dùng L1 chuẩn hóa. Chọn checkpoint theo mAP50–95 validation và ngưỡng theo micro F1 ở IoU 0,50. [Tài liệu YOLO26](https://docs.ultralytics.com/models/yolo26/) · [Chạy thử trên 12 ảnh mỗi tập](../outputs/train/yolo26n_policenta_void_g1_g5_v2_smoke_20261212T194728Z_1fcc19zn/validation_results.json) · [Cấu hình chạy chính](../outputs/train/yolo26n_policenta_void_g1_g5_v2_train_20261212T194922Z_2rmn4lh5/configuration.json)

Lệnh tái lập riêng YOLO26n khi cần mở một thí nghiệm mới. Lệnh huấn luyện mặc định không truyền `--model` vẫn chạy ba mô hình ban đầu.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison --dataset policenta_void_g1_g5_v2 smoke --model yolo26n
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison --dataset policenta_void_g1_g5_v2 train --model yolo26n --epochs 30 --batch 4 --seed 42 --patience 12
```

Lệnh `test --run` và `latency --run` nhận diện nhóm mô hình từ `configuration.json` của thư mục huấn luyện. Lệnh test từ chối ghi đè kết quả cũ. Trình vẽ nhận thêm `--extra-results` và `--extra-latency` là hai tệp kết quả của YOLO26n bên cạnh cặp kết quả gốc. Các biểu đồ mở rộng có thư mục riêng và chỉ ghép khi điều kiện đo, danh sách ảnh và checkpoint khớp.

### Phương án khác chưa thực hiện

Faster R-CNN MobileNetV3-Large 320 FPN từng được cân nhắc. Kiến trúc đề xuất vùng rồi phân loại và chỉnh khung, giúp bổ sung một detector hai giai đoạn bên cạnh SSDLite và YOLO11. Bản MobileNetV3 cho phép đối chiếu với SSDLite trong cùng họ backbone. [Torchvision Faster R-CNN](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.fasterrcnn_mobilenet_v3_large_320_fpn.html) · [Bài báo Faster R-CNN](https://arxiv.org/abs/1506.01497)

Đây là thí nghiệm đề xuất. Dùng cùng split Policenta G1–G5, trọng số khởi tạo có ghi nguồn và quy tắc bỏ qua vùng mơ hồ. Chọn ngưỡng trên validation, chấm cùng test đã khóa và báo mAP50–95, Recall G1 hẹp, số báo nhầm G1 và độ trễ. Việc so YOLO11n ở 640 và 960 px trả lời riêng câu hỏi về kích thước đầu vào.

## Kiểm tra kỹ thuật pipeline Policenta G1–G5

Ba detector đã chạy thử một epoch mỗi mô hình trên RTX 4060. Lượt thử dùng chung mẫu 12 ảnh train và 12 ảnh validation có đủ năm lớp và có ảnh bỏ qua toàn ảnh. Cả ba thực hiện 11 bước optimizer trong 12 lô batch 1, lưu và xác minh checkpoint, xuất dự đoán validation đúng mã lớp và chấm bằng bộ đánh giá dùng chung. [Cấu hình và danh sách ảnh](../outputs/train/prompt6a_policenta_void_g1_g5_v2_smoke_20261211T235037Z_87ns61hk/configuration.json) · [Bằng chứng lưu checkpoint và chấm validation](../outputs/train/prompt6a_policenta_void_g1_g5_v2_smoke_20261211T235037Z_87ns61hk/validation_results.json)

## Các lượt đối chiếu trước

Mốc trước khi train lại là chấm cùng dự đoán YOLO11n-light trên 197 ảnh validation Policenta. Giữ ngưỡng 0,231174, mAP50–95 là 20,73% theo nhãn `public_v5` và 28,98% theo nhãn `policenta_void_approved_v1`. Số khung đúng lần lượt là 295 và 247. Hai điểm dùng cùng checkpoint đã lưu và đo ảnh hưởng của phiên bản nhãn. [Bảng đối chiếu validation](../outputs/audits/policenta_duyet_lai_validation_001/report.md)

Bộ `policenta_void_full_v1` giữ đủ 1.045 ảnh và thông tin giám sát theo vùng. Lượt dùng split đầy đủ cần bộ huấn luyện và bộ chấm đọc các vùng bỏ qua. [Phạm vi và nhãn bộ đầy đủ](../data/processed/policenta_void_full_v1/dataset_card.md)

`policenta_void_chot_v1` lưu tập con 145 train, 50 validation và 41 test đã chốt nhãn toàn ảnh. [Hồ sơ tập con](../data/processed/policenta_void_chot_v1/dataset_card.md) · [Quy tắc và bằng chứng rà](POLICENTA_RECHECK.md)

Prompt 4 đã chạy thử SSDLite320–MobileNetV3 Large và YOLO11n trên `public_v0`. Prompt 6A đã chạy thử cả ba detector trên `public_v1` và huấn luyện chính thức trên `public_v5`. `policenta_approved/v002` lưu riêng 930 ảnh phát triển Policenta đã chốt. [Prompt 6A](CODEX_PROMPTS.md#prompt-6a) · [Dataset card public_v1](../data/processed/public_v1/dataset_card.md) · [Tiến độ](PROJECT_STATUS.md)

Bộ ghép ba nguồn `public_v5` có 1.344 ảnh train, 398 validation và 181 test. Đã kiểm tra bằng `--dataset public_v5 preflight`. Chọn `--dataset public_v5` khi chạy thực nghiệm trên bộ này. [Hồ sơ public_v5](../data/processed/public_v5/dataset_card.md)

| Mã theo MASTER_PLAN | Điều kiện bắt đầu | Kết quả thực đo |
|---|---|---|
| P0 | `public_v0` đã khóa. Dùng 23 train, 17 validation và seed 42. | Đạt trên CUDA. [SSDLite, 12 bước](../outputs/train/prompt4_ssdlite_20261205T003750Z_0nuyyccv/ssdlite320/run.json) · [YOLO11n, 6 bước](../outputs/train/prompt4_yolo_20261205T003756Z_btxedrv6/yolo11n/summary.json) |
| B1: SSDLite320–MobileNetV3 Large (baseline) | Dùng cùng manifest khóa với E1 và E2. | Hoàn tất 20 epoch trên `public_v5`. |
| E1: YOLO11n | So với B1 về chất lượng phát hiện và thời gian xử lý trên cùng ảnh. | Hoàn tất 26 epoch trên `public_v5`. |
| E2: YOLO11s | So với B1 và với E1. Dùng cùng kích thước ảnh và chính sách huấn luyện với E1 để so quy mô YOLO11. | Hoàn tất 26 epoch trên `public_v5`. |
| E0 (tùy chọn) | So sánh tác động của việc thêm FYP khi cả hai phiên bản public đã khóa và có cùng tập đánh giá độc lập. | Chưa chạy |
| B0 | Có crop và nhãn slot PS MART đã xác nhận | Chưa chạy |

## So sánh chính thức Prompt 6A trên public_v5

Ngày 11/12/2026, cả ba detector dùng cùng 1.344 ảnh train và 398 ảnh validation trên RTX 4060 Laptop GPU. Lượt chạy dùng trọng số COCO, batch 4, seed 42, FP32, tối đa 50 epoch và dừng sớm sau 12 epoch không cải thiện theo tiêu chí chọn checkpoint. Thời lượng gồm chuẩn bị dữ liệu và validation trong bước huấn luyện của từng mô hình. [Cấu hình lượt chạy](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/configuration.json)

| Mô hình | Đầu vào | Epoch đã chạy | Epoch tốt nhất | Thời lượng huấn luyện |
|---|---:|---:|---:|---:|
| SSDLite320–MobileNetV3 Large (baseline) | 320 × 320 | 20 | 8 | 12 phút 09 giây |
| YOLO11n | `imgsz=640` | 26 | 14 | 28 phút 18 giây |
| YOLO11s | `imgsz=640` | 26 | 14 | 33 phút 23 giây |

### Chất lượng trên validation

Chấm trên cùng 398 ảnh bằng bộ chấm chung. Precision, Recall và F1 dùng ngưỡng tối đa F1 trên validation tại IoU 0,50. Chênh lệch mAP50–95 tính bằng điểm phần trăm. [Điểm validation và ngưỡng chính xác](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/validation_results.json)

| Mô hình | mAP50 | mAP50–95 | Chênh mAP50–95 so với baseline | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| SSDLite320–MobileNetV3 Large (baseline) | 11,42% | 3,47% | — | 21,19% | 18,88% | 19,97% |
| YOLO11n | 43,91% | 17,61% | +14,15 | 54,65% | 41,05% | 46,88% |
| YOLO11s | 42,10% | 16,89% | +13,42 | 53,49% | 40,24% | 45,93% |

### Chất lượng trên test

Chấm cùng 181 tệp test `public_v5` với checkpoint và ngưỡng đã lưu từ validation. Chênh lệch mAP50–95 tính bằng điểm phần trăm trước khi làm tròn. [Kết quả test đầy đủ](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/test/results.json)

| Mô hình | mAP50 | mAP50–95 | Chênh mAP50–95 so với baseline | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| SSDLite320–MobileNetV3 Large (baseline) | 9,68% | 2,38% | — | 25,75% | 14,49% | 18,54% |
| YOLO11n | 37,03% | 12,89% | +10,50 | 57,44% | 30,58% | 39,91% |
| YOLO11s | 35,98% | 12,11% | +9,73 | 58,10% | 31,42% | 40,79% |

| Mô hình | Khung đúng | Khung báo nhầm | Khung bỏ sót | Ảnh âm tính bị báo nhầm | mAP50–95 trên 171 ảnh đại diện SHA-256 | F1 trên 171 ảnh đại diện SHA-256 |
|---|---:|---:|---:|---:|---:|---:|
| SSDLite320–MobileNetV3 Large (baseline) | 172 | 496 | 1.015 | 7/8 | 2,51% | 18,83% |
| YOLO11n | 363 | 269 | 824 | 2/8 | 13,79% | 40,68% |
| YOLO11s | 373 | 269 | 814 | 3/8 | 12,84% | 41,50% |

Các số đếm khung dùng ngưỡng vận hành và ghép tại IoU 0,50 với 1.187 khung nhãn. Chỉ số báo nhầm trên ảnh âm tính đếm ảnh có ít nhất một khung đạt ngưỡng. [Dự đoán SSDLite](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/test/ssdlite_predictions.json) · [Dự đoán YOLO11n](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/test/yolo11n_predictions.json) · [Dự đoán YOLO11s](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/test/yolo11s_predictions.json)

#### Độ phủ theo ảnh và khác biệt giữa các nguồn

Tính lại từ dự đoán đã lưu trên 171 ảnh đại diện SHA-256, gồm 163 ảnh có vùng trống theo nhãn và 8 ảnh âm tính. Khung đúng phải đạt ngưỡng của lượt chạy và IoU 0,50. Tổng số lần ghép đúng, báo nhầm và bỏ sót khớp với kết quả đã lưu.

| Mô hình | Ảnh có ít nhất một vùng được phát hiện đúng | Ảnh được phát hiện đủ vùng theo nhãn | Ảnh âm tính bị báo nhầm |
|---|---:|---:|---:|
| SSDLite320–MobileNetV3 Large (baseline) | 93/163 | 4/163 | 7/8 |
| YOLO11n | 121/163 | 12/163 | 2/8 |
| YOLO11s | 126/163 | 11/163 | 3/8 |

| Nguồn test | Số ảnh đại diện | Số khung nhãn | mAP50–95 YOLO11n | Recall YOLO11n |
|---|---:|---:|---:|---:|
| Policenta v15 | 112 | 738 | 18,32% | 31,17% |
| FYP v4 | 40 | 277 | 8,70% | 33,94% |
| Retail v2 | 19 | 93 | 9,27% | 22,58% |

YOLO11n có mAP50–95 và F1 cao nhất trên validation. Trên test, độ phủ theo ảnh cao hơn độ phủ theo từng vùng. Retail có số ảnh test nhỏ nhất và Recall thấp nhất trong ba nguồn. FYP có chênh lệch mAP50–95 lớn nhất giữa 17 ảnh validation và 40 ảnh test đại diện, từ 22,27% xuống 8,70%.

#### Phân tích vùng YOLO11n bỏ sót

Trong 824 vùng bị bỏ sót trên 181 tệp test, có 554 vùng có dự đoán đạt IoU 0,50 với điểm tin cậy cao nhất dưới ngưỡng đã khóa 0,221748. Trung vị của điểm cao nhất trong các khung đạt IoU 0,50 ở nhóm này là 0,0302. Với 270 vùng còn lại, mọi khung đã lưu đều có IoU dưới 0,50. Trên 171 ảnh đại diện SHA-256, hai số tương ứng là 533 và 230. [Dự đoán và điểm tin cậy](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/test/yolo11n_predictions.json) · [Ngưỡng vận hành](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/yolo11n/selection.json)

Tính cạnh ngắn của khung nhãn sau khi đưa cạnh dài của ảnh về 640 px. YOLO11n phát hiện đúng 152/767 vùng có cạnh ngắn dưới 32 px (19,8%) và 211/420 vùng còn lại (50,2%). YOLO11s cũng phát hiện đúng 152/767 vùng thuộc nhóm hẹp. Các phép đổi màu, xoay và đổi tỉ lệ đã tắt trong cấu hình huấn luyện của lượt này. [Cấu hình YOLO11n](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/yolo11n/train/args.yaml)

[Ba ảnh test có khung nhãn và dự đoán phóng to](../outputs/audits/public_v5_yolo11n_error_examples_001/ba_anh_vi_du.png)

Ngày 12/12/2026 đã phân tích thêm ảnh hưởng của kích thước vùng, điểm tin cậy, độ khớp khung, nguồn nhãn và kích thước suy luận. [Phân tích nguyên nhân và số đo](DETECTOR_DIAGNOSTICS_20261212.md)

Lượt đánh giá dữ liệu tiếp theo kiểm tra toàn bộ cặp ảnh–nhãn và xem trực quan 33 ảnh. Có một ví dụ về vùng trống chưa được khoanh trong test Retail làm đổi cách chấm một dự đoán. [Đánh giá chất lượng public_v5](DATA_QUALITY_REVIEW_20261212.md)

Quy trình cải thiện đã tạo lô rà validation và train, có mốc từ dự đoán lưu và công cụ khóa A/B. Các số đo trước/sau và lượt train đối chứng chờ nhãn được duyệt. [Gói rà và lệnh thực nghiệm](PUBLIC_GAP_EXPERIMENT.md)

### Tốc độ nhận diện

Đo bằng FP32, batch 1 trên cùng 40 ảnh validation, seed lấy mẫu 42 và khởi động nóng trước khi đo. Thời gian mô hình tính từ đầu vào đã chuẩn bị đến kết quả hậu xử lý. Thời gian đầu cuối tính từ tệp JPEG đến khung trong tọa độ ảnh gốc. Đơn vị là ms/ảnh. [Số đo và danh sách ảnh](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/latency_wf89f7rn/results.json)

| Mô hình | Mô hình median | Mô hình p90 | Đầu cuối median | Đầu cuối p90 |
|---|---:|---:|---:|---:|
| SSDLite320–MobileNetV3 Large (baseline) | 16,52 | 19,85 | 19,83 | 25,01 |
| YOLO11n | 6,55 | 9,26 | 10,36 | 12,90 |
| YOLO11s | 6,63 | 7,17 | 10,43 | 11,47 |

## Đối chiếu tăng cường ảnh cho YOLO11n

Ca 03 và 04 trong lô validation cần xác nhận lại biên vùng trống. Lượt đối chiếu dùng `public_v5` đã khóa để đo tác động của tăng cường ảnh. Chạy riêng YOLO11n từ `yolo11n.pt` pretrained COCO, `imgsz=640`, batch 4, seed 42, FP32, tối đa 50 epoch và dừng sớm sau 12 epoch. Cấu hình thêm `hsv_v=0.15`, `degrees=3.0` và `scale=0.10` vào bộ nạp train. Tập validation gồm 398 ảnh gốc và dùng cùng bộ chấm với lượt trước. [Lô rà validation](../outputs/audits/public_v5_val_yolo11n_review_001/README.md)

**Cập nhật kiểm chứng ngày 12/12/2026:** lượt tăng cường đã hoàn tất 31 epoch, chọn epoch 19, thời gian huấn luyện khoảng 40 phút 33 giây. Đã chạy công cụ đối chiếu từ dự đoán validation đã lưu; hash checkpoint, manifest, cấu hình và các chỉ số khớp. [Run tăng cường](../outputs/train/prompt6a_public_v5_yolo11n-light_20261211T113446Z_t05i9exd/validation_results.json)

| Chỉ số trên 398 ảnh validation | YOLO11n ban đầu | YOLO11n tăng cường |
|---|---:|---:|
| mAP50 | 43,91% | 48,11% |
| mAP50–95 | 17,61% | 20,29% |
| Precision | 54,65% | 58,87% |
| Recall | 41,05% | 43,13% |
| F1 | 46,88% | 49,78% |
| Khung báo nhầm | 590 | 522 |
| Ảnh âm tính bị báo nhầm | 14/32 | 10/32 |
| Vùng hẹp tìm đúng | 353/1.187 (29,74%) | 369/1.187 (31,09%) |

Mỗi cột dùng ngưỡng tối đa F1 riêng chọn trên validation: 0,221748 và 0,231174. Nếu giữ ngân sách báo nhầm của lượt ban đầu, công cụ tìm ngưỡng 0,217184 cho lượt mới: 589 khung báo nhầm, 10 ảnh âm bị cảnh báo và 387/1.187 vùng hẹp tìm đúng (32,60%). Đây là điểm vận hành tham khảo trên validation, chưa phải quyết định thay ngưỡng triển khai.

Chưa có kết quả test hoặc latency riêng cho lượt tăng cường. Kết quả test của ba cấu hình ban đầu giữ nguyên. Test đã được xem và phân tích lỗi trước vòng cải tiến này; khi báo kết quả cải tiến phải công bố lịch sử đó và ưu tiên một lượt kiểm tra độc lập mới sau khi khóa cấu hình. Không coi cải thiện validation là bằng chứng đã cải thiện tại PS MART.

Lệnh huấn luyện dưới đây dùng để tái lập trong một run mới; không cần chạy lại để lấy kết quả đã có. Đường dẫn bắt đầu bằng `Run directory` là thư mục của lượt mới.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison --dataset public_v5 yolo11n-light --epochs 50 --batch 4 --seed 42 --patience 12
```

Sau khi có `validation_results.json`, dùng đường dẫn `Run directory` để chạy công cụ đối chiếu.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.compare_yolo_augmentation --run '<Run directory>'
```

Bảng đối chiếu báo mAP50–95, Recall vùng hẹp và số cảnh báo sai ở ngưỡng tối đa F1 của mỗi lượt. Công cụ cũng tính điểm vận hành của lượt mới với tối đa 590 khung báo nhầm và 14 ảnh âm tính bị cảnh báo. Đây là mức quan sát được của YOLO11n trước tăng cường, khi tìm được 353/1.187 vùng hẹp trên validation. Việc chọn cấu hình và ngưỡng cho lượt cải tiến dùng kết quả validation.

## Chạy thử Prompt 6A trên bản gộp public_v1

Ngày 10/12/2026, cả ba detector fine-tune một epoch từ trọng số COCO đã kiểm tra SHA-256 trên RTX 4060 Laptop GPU. Mỗi mô hình dùng cùng 749 ảnh train, 214 ảnh validation, seed 42, batch 4, FP32 và 188 bước optimizer. SSDLite dùng 320 × 320. Hai YOLO dùng `imgsz=640`. Từ lúc ghi cấu hình tới lúc lưu bảng validation mất khoảng 2 phút 29 giây cho cả ba, gồm chuẩn bị dữ liệu và nạp lại checkpoint. [Cấu hình](../outputs/train/prompt6a_public_v1_pilot_20261210T024237Z_1uxbn77_/configuration.json) · [Kết quả](../outputs/train/prompt6a_public_v1_pilot_20261210T024237Z_1uxbn77_/validation_results.json)

| Mô hình | mAP50 | mAP50–95 | F1 tại ngưỡng chọn trên validation |
|---|---:|---:|---:|
| SSDLite320–MobileNetV3 Large | 0,088 | 0,026 | 0,180 |
| YOLO11n | 0,296 | 0,104 | 0,384 |
| YOLO11s | 0,239 | 0,084 | 0,321 |

Bảng dùng bộ chấm chung trên dự đoán của checkpoint đã nạp lại. Tập test vẫn chờ huấn luyện chính thức và khóa ngưỡng. Bộ gộp đủ điều kiện kỹ thuật để chạy so sánh. FYP đóng góp 67 ảnh train thuộc một nhóm liên kết ứng viên và 17 ảnh validation thuộc 10 nhóm. FYP validation không có ảnh âm tính. Test kế thừa gồm 20 ảnh Policenta, trong đó chỉ có hai ảnh âm tính. Khi báo cáo cần giới hạn kết luận theo phạm vi mẫu này. [Dataset card](../data/processed/public_v1/dataset_card.md) · [Liên kết nhóm](../data/processed/public_v1/group_links.csv)

Tái lập lượt một epoch trong một thư mục kết quả mới.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison preflight
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison pilot
```

## Tập test mở rộng cho bản public_v1

Dùng cùng `public_test/v001` cho ba checkpoint đã chọn trên validation của lượt chính thức. Kết quả lưu hash của manifest train và test và báo cả điểm trên 162 tệp lẫn điểm trên 152 ảnh đại diện SHA-256. Hai trong số 162 ảnh là ảnh âm tính đã xác nhận. [Hồ sơ tập test](../data/processed/public_test/v001/dataset_card.md)

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.build_public_test --verify
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison test --run '<thư-mục-run-chính-thức>' --test-set public_test/v001
```

Tái lập P0 trong workspace đã cài [môi trường huấn luyện](WINDOWS_STORAGE.md#8-khi-chuyển-sang-huấn-luyện) và có hai tệp trọng số đúng [SHA-256](../models/pretrained/checkpoints.json). Mỗi lệnh mô hình tạo một thư mục mới trong `outputs/train`.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.smoke_train environment
& '.\scripts\project-python.ps1' -B -m src.psmart.smoke_train ssdlite
& '.\scripts\project-python.ps1' -B -m src.psmart.smoke_train yolo
```

Mỗi run thực hiện sẽ có mã riêng, phiên bản dữ liệu và hash manifest, checkpoint khởi tạo, lệnh và cấu hình, phần cứng và phiên bản thư viện, số bước thực chạy, cách chọn cấu hình bằng validation và đường dẫn đến kết quả đo. Báo cáo `public_test` và `psmart_test` riêng. Nếu PS MART chưa đủ nhóm độc lập để làm tập đánh giá, ghi phạm vi các ca kiểm tra tại cửa hàng và giới hạn kết luận.

Demo có thể dùng ảnh kệ mới được chọn ngẫu nhiên để xem detector khoanh ở đâu. So sánh định lượng dùng cùng tập test có nhãn và giữ riêng cho cả B1, E1, E2. Nếu lấy ngẫu nhiên một phần tập test để báo cáo, chốt danh sách hoặc seed trước và dùng chung cho cả ba.

So ba detector bằng mAP50, mAP50–95, Precision, Recall và thời gian xử lý. Dùng chung bộ chấm box trong tọa độ ảnh gốc. Chọn ngưỡng báo cáo Precision/Recall trên validation, đo tốc độ với cùng phần cứng, batch 1, cùng độ chính xác số và đồng bộ GPU. Ghi SSDLite dùng đầu vào 320 × 320, ghi `imgsz` và tiền xử lý của cả hai YOLO. Chênh lệch giữa SSDLite và YOLO phản ánh toàn bộ cấu hình chạy, gồm cả kích thước đầu vào. [Torchvision SSDLite](https://docs.pytorch.org/vision/stable/models/ssdlite.html) · [Ultralytics YOLO11](https://docs.ultralytics.com/models/yolo11/).
