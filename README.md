# PS MART Shelf AI

> **Khi tải mã nguồn từ GitHub**
> Repo gồm mã nguồn, kiểm thử, tài liệu, danh mục dữ liệu công khai và một số kết quả tổng hợp. Ảnh, trọng số mô hình, thư mục `outputs/` và gói nộp bài được lưu riêng. Để chạy lại bản demo đã huấn luyện, cần khôi phục các tệp tương ứng theo [hướng dẫn V3.1](docs/POLICENTA_V31_RUNBOOK.md). Các liên kết `127.0.0.1` chỉ mở được khi máy chủ đang chạy trên máy của bạn.

## Bản trình diễn V3.1 · Dữ liệu Policenta V3

[Kiểm tra kệ](http://127.0.0.1:8765/?training=v31#kiem-tra) · [Cùng ảnh, bốn mô hình](http://127.0.0.1:8765/?training=v31#doi-chieu-anh) · [Đối chứng V3 và V3.1](http://127.0.0.1:8765/?training=v31#doi-chung) · [Chọn V3](http://127.0.0.1:8765/?training=v3#kiem-tra)

Chạy từ PowerShell tại gốc dự án trên ổ D nếu máy chủ chưa mở. Lệnh này phục vụ cả hai phiên bản.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.v31.web --port 8765 --device auto
```

Chọn **V3** hoặc **V3.1** để chạy lại trên cùng ảnh. Chỉ G1 Trống thật gợi ý kiểm tra kệ. Web mặc định YOLO11n theo validation. Cả bốn mô hình đã được huấn luyện và chấm trên cùng dữ liệu đã khóa. Trên test, mAP50–95 của YOLO11s tăng 1,03 điểm phần trăm, YOLO26n tăng 0,21 điểm. YOLO11n giảm 0,31 điểm và SSDLite giảm 0,44 điểm. Chưa có bằng chứng cải thiện đồng đều.

[Kết quả và lỗi](docs/POLICENTA_V31_RESULTS.md) · [19 lượt đối chứng](docs/POLICENTA_V31_TRIALS.md) · [Lệnh kiểm chứng](docs/POLICENTA_V31_RUNBOOK.md) · [Báo cáo PDF](deliverables/v31/baseline_report.pdf) · [Bảng chỉ số](deliverables/v31/metrics.csv)

---

## Policenta V3 · Bản trình diễn ngày 13/12/2026

Đề tài **Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng**. Bản hiện tại tìm và phân loại khoảng trống trên ảnh kệ. Ba lớp là G1 Trống thật, G2 Hở giữa, G3 Hở trên. Chỉ G1 gợi ý kiểm tra. Không suy ra tồn kho hay sản phẩm cụ thể từ khung.

[Kiểm tra kệ](http://127.0.0.1:8765/#kiem-tra) · [Đối chiếu ảnh](http://127.0.0.1:8765/#doi-chieu-anh) · [Kết quả thực nghiệm](http://127.0.0.1:8765/#so-sanh)

[Quá trình học](http://127.0.0.1:8765/#qua-trinh-hoc) · [Ngưỡng và lỗi](http://127.0.0.1:8765/#nguong-va-loi) · [Giải thích baseline và kế hoạch nâng cấp](docs/PLAN_WEB_BASELINE.md)

Mở [hướng dẫn khởi động](START_HERE.md) và [kịch bản trình diễn 60 giây](docs/WEB_DEMO.md). Bốn mô hình đã huấn luyện trên một [khóa V3](data/processed/policenta_void_3class_v3/lock.json). Web mặc định YOLO11n theo validation. Kết quả test ở ngưỡng đã khóa là 215/349 G1 đúng và 111 báo nhầm G1. [Báo cáo PDF](deliverables/v3/baseline_report.pdf) · [CSV](deliverables/v3/scores.csv)

[Dữ liệu và cách gắn nhãn](docs/POLICENTA_V3_DATA.md) · [Thử nghiệm A–D](docs/POLICENTA_V3_TRIALS.md) · [Bảng điểm và phân tích lỗi](docs/POLICENTA_V3_RESULTS.md) · [Lệnh tái kiểm tra](docs/POLICENTA_V3_RUNBOOK.md)

---

## Hồ sơ lịch sử V2 và các phiên bản trước

Các mô tả và số đo từ đây trở xuống phản ánh trạng thái tại thời điểm ghi nhận. Dùng hướng dẫn V3 ở đầu trang cho phiên bản hiện tại.

Đề tài **Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng**. MVP học thuật hoàn thành khi đạt các tiêu chí trong [kế hoạch tổng thể](docs/MASTER_PLAN.md). Lịch 10 ngày là mốc tham khảo và có thể rút ngắn theo tiến độ thực tế.

**Bắt đầu tại [START_HERE.md](START_HERE.md).** Workspace hiện tại là `D:\PSMart_CV`. Bản `policenta_void_full_v1` giữ đủ 1.045 ảnh Policenta, gồm 682 train, 197 validation, 112 test và 54 ảnh đối chiếu cùng cảnh. Bản `policenta_void_chot_v1` chứa phần nhãn toàn ảnh đã chốt. Các kết quả trước đây dùng `public_v5`. [Bộ Policenta đầy đủ](data/processed/policenta_void_full_v1/dataset_card.md) · [Rà nhãn Policenta](docs/POLICENTA_RECHECK.md) · [Tiến độ](docs/PROJECT_STATUS.md)

Bản Policenta hiện hành `policenta_void_g1_g5_v2` lưu nhãn năm lớp theo Void gốc, với 991 ảnh trong ba split chính và 54 ảnh đối chiếu riêng. Trình train và bộ chấm hỗ trợ vùng bỏ qua. Bản `policenta_void_approved_v1` lưu mốc G1. [Hồ sơ năm lớp](data/processed/policenta_void_g1_g5_v2/dataset_card.md) · [Cách kiểm tra pipeline](START_HERE.md#bước-tiếp-theo)

[Website PS MART Shelf AI](http://127.0.0.1:8767/#kiem-tra) tự mở P087 bằng YOLO11n. Có thể tải ảnh lên, soi cùng vị trí với SSDLite320, YOLO11n, YOLO11s và YOLO26n, bật nhãn tham chiếu của ảnh mẫu và tra sáu nhóm biểu đồ. [Hướng dẫn và kịch bản trình diễn](docs/WEB_DEMO.md) · [Báo cáo bốn mô hình](deliverables/yolo26n/baseline_report.pdf) · [Ảnh kiểm thử](docs/WEB_DEMO.md#kiểm-thử-và-giới-hạn)

Bộ gộp `public_v1` gồm Policenta v15 và FYP v4 theo một cấu trúc YOLO chung. Gói có 749 ảnh train, 214 validation và 20 test đã khóa. [Dataset card bộ gộp](data/processed/public_v1/dataset_card.md) · [Cấu hình YOLO](data/processed/public_v1/data.yaml)

## Hai luồng sử dụng

- **Demo phát hiện vùng trống.** Tải ảnh kệ hoặc chọn ảnh mẫu. Người dùng lọc theo nhóm G1–G5, chọn khung để phóng to, đánh dấu G1 cần kiểm tra hoặc báo nhầm và đối chiếu dự đoán giữa các mô hình. Quyết định chỉ lưu tạm trong phiên. Luồng này dùng được với kệ chưa đăng ký.
- **Kiểm tra kệ đã đăng ký.** Chọn kệ, tải hoặc chụp ảnh, căn chỉnh với ảnh tham chiếu rồi đối chiếu các vị trí với sơ đồ trưng bày có phiên bản. Khi có dữ liệu thật và căn chỉnh hợp lệ, hệ thống có thể hiển thị mặt hàng **dự kiến** ở vị trí cần kiểm tra.

Detector của demo dự đoán khung G1–G5 và dùng G1 để đưa ra vị trí nghi trống cần kiểm tra. Trong luồng kệ đăng ký, tên mặt hàng dự kiến lấy từ sơ đồ và ảnh phát hiện cung cấp bằng chứng về vị trí. [Phạm vi ứng dụng](docs/MASTER_PLAN.md)

## Trạng thái triển khai

| Hạng mục | Bằng chứng hiện có |
|---|---|
| Môi trường Windows | Python trong `.venv`, cache và thư mục tạm trong dự án trên D đã được kiểm tra. |
| Policenta v15 | Audit kỹ thuật có 1.045 ảnh đọc được. `policenta_approved/v002` chứa đủ 930 ảnh phát triển người dùng đã chốt, với nhãn có sẵn tại thời điểm chốt, gồm cả nhãn nguồn. |
| FYP v4 | Audit kỹ thuật có 497 tệp ảnh đọc được. `public_v5` dùng 134 tệp FYP sau khi lọc ảnh trùng và giữ riêng các ảnh có liên hệ với test. |
| PS MART | `batch_001` có 49 ảnh JPEG, đã duyệt nhãn 9 ảnh. [Gói Prompt 5](data/working/label_review/psmart_review_001/labeling_rules.md) có bản làm việc, 12 mục nhóm ứng viên và lô ảnh rà tiếp theo. Đề xuất giữ riêng để kiểm tra tại cửa hàng. |
| Dataset huấn luyện đối chiếu | Bản khóa Policenta G1–G5 gồm 682 ảnh train, 197 validation và 112 test. [Hồ sơ bộ dữ liệu](data/processed/policenta_void_g1_g5_v2/dataset_card.md) |
| Mô hình | Đã huấn luyện, chấm test và đo thời gian xử lý bốn mô hình trên Policenta G1–G5. YOLO11n là lựa chọn mặc định theo validation. [Bảng so sánh](docs/EXPERIMENTS.md#so-sánh-chính-thức-trên-policenta-g1g5) |

Chi tiết, đường dẫn audit và quyết định còn chờ được ghi tại [PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

## Mô hình và kiểm thử

So sánh **SSDLite320–MobileNetV3 Large** làm baseline với **YOLO11n**, **YOLO11s** và **YOLO26n** trên cùng phiên bản dữ liệu và danh sách ảnh có nhãn đã khóa. Chọn checkpoint và ngưỡng trên validation. Chấm chất lượng trên test và đo tốc độ trên 40 ảnh validation. Các kết quả này chỉ áp dụng cho Policenta. Xem [sổ thực nghiệm](docs/EXPERIMENTS.md).

## Chạy kiểm tra môi trường

Từ PowerShell trong workspace:

```powershell
& '.\scripts\project-python.ps1' -m src.psmart.check_environment
```

Dùng launcher của dự án để nạp cache và thư mục tạm đúng chỗ. Trong VS Code, chọn `D:\PSMart_CV\.venv\Scripts\python.exe` nếu trình thông dịch hiện tại khác. Xem [quy ước lưu trữ Windows](docs/WINDOWS_STORAGE.md), [hướng dẫn dữ liệu](docs/DATASET_GUIDE.md) và [prompt theo từng giai đoạn](docs/CODEX_PROMPTS.md).
