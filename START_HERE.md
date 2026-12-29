# Bắt đầu từ trạng thái hiện tại

## Mở V3.1 và V3 trên cùng một trang

[Kiểm tra kệ](http://127.0.0.1:8765/?training=v31#kiem-tra) · [Cùng ảnh, bốn mô hình](http://127.0.0.1:8765/?training=v31#doi-chieu-anh) · [Đối chứng V3 và V3.1](http://127.0.0.1:8765/?training=v31#doi-chung) · [Chọn V3](http://127.0.0.1:8765/?training=v3#kiem-tra)

Nếu máy chủ chưa chạy, mở PowerShell ở gốc dự án trên ổ D và dùng lệnh sau.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.v31.web --port 8765 --device auto
```

Thử P087 bằng YOLO11n. Đổi phiên bản để xem 8 khung của V3 và 5 khung của V3.1 ở hai ngưỡng đã khóa. Số dự đoán tự nó chưa cho biết mô hình nào đúng hơn. Bật **Nhãn tham chiếu** và mở **Đối chứng V3.1** trong **Kết quả thực nghiệm**. Chọn Test và YOLO11s để xem số vùng G1 tìm thêm cùng mức tăng báo nhầm.

[Kết quả và lỗi](docs/POLICENTA_V31_RESULTS.md) · [19 lượt đối chứng](docs/POLICENTA_V31_TRIALS.md) · [Lệnh kiểm chứng](docs/POLICENTA_V31_RUNBOOK.md) · [Báo cáo PDF](deliverables/v31/baseline_report.pdf) · [Bảng chỉ số](deliverables/v31/metrics.csv)

---

## Chạy bản ba lớp Policenta V3

[Kiểm tra kệ](http://127.0.0.1:8765/#kiem-tra) · [Đối chiếu ảnh](http://127.0.0.1:8765/#doi-chieu-anh) · [Kết quả thực nghiệm](http://127.0.0.1:8765/#so-sanh)

Nếu máy chủ đã chạy, tải lại trang và kiểm tra dòng **V3 · 4 mô hình sẵn sàng** ở góc phải trên máy tính. Nếu chưa chạy, mở PowerShell từ thư mục gốc dự án trên ổ D rồi chạy lệnh sau.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.web_demo --dataset policenta_void_3class_v3 --port 8765
```

1. Thử P087 với YOLO11n mặc định. Chọn khe G1 số 2 và bật **Nhãn tham chiếu**. Vùng gạch chéo chưa được dùng để chấm.
2. Đối chiếu cùng ảnh với YOLO26n, rồi xem cả bốn mô hình. Thử P041 để thấy trường hợp YOLO11n bỏ sót G1. Thư viện có 197 ảnh validation.
3. Mở bảng thực nghiệm hoặc [tải PDF](deliverables/v3/baseline_report.pdf). Xem [kịch bản 60 giây](docs/WEB_DEMO.md) và [tra cứu các Void gốc](data/processed/policenta_void_3class_v3/tra_cuu.html).

[Dữ liệu và cách gắn nhãn](docs/POLICENTA_V3_DATA.md) · [Thử nghiệm A–D](docs/POLICENTA_V3_TRIALS.md) · [Bảng điểm và phân tích lỗi](docs/POLICENTA_V3_RESULTS.md) · [Lệnh tái kiểm tra](docs/POLICENTA_V3_RUNBOOK.md)

Để chạy lại V2 năm lớp ở cổng riêng, dùng lệnh sau.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.web_demo --dataset policenta_void_g1_g5_v2 --port 8767
```

---

## Hồ sơ lịch sử V2 và các phiên bản trước

Các mô tả và số đo từ đây trở xuống phản ánh trạng thái tại thời điểm ghi nhận. Dùng hướng dẫn V3 ở đầu trang cho phiên bản hiện tại.

Mở workspace **`D:\PSMart_CV`** trong VS Code. Môi trường dataset và audit kỹ thuật đã có. Đọc [tiến độ và bằng chứng](docs/PROJECT_STATUS.md) trước khi chạy lệnh để dùng lại những kết quả còn phù hợp.

## Bước tiếp theo

Mở [Kiểm tra kệ](http://127.0.0.1:8767/#kiem-tra) khi máy chủ đang chạy. Thử ảnh P087, chọn khe G1 hẹp rồi chuyển sang [Đối chiếu ảnh](http://127.0.0.1:8767/#doi-chieu-anh) và [Kết quả thực nghiệm](http://127.0.0.1:8767/#so-sanh). [Kịch bản demo 60 giây](docs/WEB_DEMO.md#kịch-bản-demo-60-giây) · [Bằng chứng kiểm thử](docs/WEB_DEMO.md#kiểm-thử-và-giới-hạn)

Nếu máy chủ chưa chạy, dùng lệnh sau từ thư mục gốc dự án. [Cách chọn mô hình](docs/WEB_DEMO.md#chọn-mô-hình) · [Báo cáo bốn mô hình](deliverables/yolo26n/baseline_report.pdf)

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.web_demo --dataset policenta_void_g1_g5_v2 --port 8767
```

Lượt [Prompt 6A](docs/CODEX_PROMPTS.md#prompt-6a) đã train, chấm test và đo tốc độ trên `policenta_void_g1_g5_v2`. Các lệnh dưới cho phép kiểm tra lại dữ liệu và chạy thử đường huấn luyện. [Kết quả năm lớp](docs/EXPERIMENTS.md#so-sánh-chính-thức-trên-policenta-g1g5)

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison --dataset policenta_void_g1_g5_v2 preflight
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison --dataset policenta_void_g1_g5_v2 smoke
```

Bản `public_v5` lưu kết quả Prompt 6A đã đo trên bộ gộp Policenta, FYP và Retail. `public_v1` và `policenta_approved/v002` là các bản dữ liệu trước đó. [Sổ thực nghiệm](docs/EXPERIMENTS.md)

Prompt 4 đã chạy thử SSDLite320–MobileNetV3 Large và YOLO11n trên GPU bằng train và validation. Lệnh tái lập và các checkpoint thử nằm trong [sổ thực nghiệm](docs/EXPERIMENTS.md).

Prompt 5 đã chuẩn bị 49 ảnh PS MART để rà riêng, trong đó chín ảnh đã duyệt. Tiếp tục bằng [lượt 4 gồm 10 ảnh](data/working/label_review/psmart_review_001/labeling_rules.md#lượt-4). Dùng cùng một phiên bản dữ liệu đã khóa cho cả ba detector trong mỗi thử nghiệm. [Prompt 6A](docs/CODEX_PROMPTS.md#prompt-6a)

## Chọn đúng tệp để tra

| Muốn xem | Tệp |
|---|---|
| Việc đã làm, số liệu và link bằng chứng | [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) |
| Phạm vi, các giai đoạn và điều kiện nghiệm thu | [MASTER_PLAN.md](docs/MASTER_PLAN.md) |
| Quy tắc gán nhãn, xử lý ảnh trùng và chia tập | [DATASET_GUIDE.md](docs/DATASET_GUIDE.md) |
| Cách kiểm tra môi trường và vị trí tài nguyên trên D | [WINDOWS_STORAGE.md](docs/WINDOWS_STORAGE.md) |
| Ba mô hình, phép đo và trạng thái thực nghiệm | [EXPERIMENTS.md](docs/EXPERIMENTS.md) |

[CODEX_HANDOFF.md](docs/CODEX_HANDOFF.md) lưu bối cảnh bàn giao. Dùng tiến độ và kế hoạch hiện hành để biết việc tiếp theo.
