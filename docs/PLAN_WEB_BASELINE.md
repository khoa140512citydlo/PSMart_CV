# Kế hoạch nâng cấp web và giải thích baseline

Cập nhật ngày 13/12/2026 cho bản trình diễn Policenta V3. Câu hỏi chính khi trình bày là mô hình nào tìm được nhiều vị trí trống thật, cái giá phải trả về báo nhầm và giới hạn của phép đo.

## Đã triển khai

| Hạng mục | Cách kiểm tra trên website |
|---|---|
| [Kiểm tra kệ](http://127.0.0.1:8765/#kiem-tra) | Mở P087. Xem số khung theo từng nhóm, lọc G1, đánh dấu, kiểm tra tiến độ và tải CSV bằng nút dưới ảnh. Chọn **So với baseline** để giữ mô hình vừa xem khi mở bảng điểm. |
| Thư viện | Trong **Thử ảnh mẫu**, chọn G1 hẹp, 4–9 khung và có vùng bỏ qua. Kết quả có 45/197 ảnh validation. Các bộ lọc dùng nhãn tham chiếu. Thử P024 để thấy đủ ba nhóm nhãn, P002 để thấy ảnh không chấm. |
| [Baseline](http://127.0.0.1:8765/#so-sanh) | Chọn mốc, chỉ số và thanh của mô hình cần phân tích. Xem **Cách đọc** để đối chiếu IoU, TP, FP, FN và công thức. Phần **Đọc kết quả theo mục tiêu** dưới bảng mở được đúng biểu đồ theo từng nhận xét. |
| [Quá trình học](http://127.0.0.1:8765/#qua-trinh-hoc) | Chọn mô hình, di chuyển theo epoch, về mốc, xem chấm lại trên train và validation rồi đối chiếu bốn thử nghiệm A–D. |
| [Ngưỡng và lỗi](http://127.0.0.1:8765/#nguong-va-loi) | Thay đổi ngưỡng để đọc Precision, Recall và F1 tại các điểm đã đo. Chọn một nguyên nhân có mã ảnh để mở đúng mô hình, khung tham chiếu và tâm vị trí lỗi. |
| Báo cáo | Tải bảng hiện tại hoặc chuỗi điểm đang xem dưới dạng CSV. PNG và PDF giữ nguyên tài liệu gốc. Trên CSV, các tỷ lệ nằm trong khoảng 0–1. CSV ảnh dùng tọa độ pixel sau khi xoay đúng chiều, gồm cả khung đang bị bộ lọc ẩn. |

## Lời giải thích có thể dùng khi bảo vệ

1. **So với baseline.** Trên 201 vị trí G1 hẹp của test, SSDLite320 tìm đúng 30 và YOLO11n tìm đúng 108. Chênh lệch 78 khe tương ứng 38,81 điểm phần trăm Recall. Khi xét toàn bộ 349 G1, YOLO11n bỏ sót ít hơn 110 và báo nhầm nhiều hơn 5. Hai cấu hình có đầu vào 320 và 640 px nên chưa thể quy hết chênh lệch cho kiến trúc.
2. **Chọn theo mục tiêu.** So với YOLO11n, YOLO11s giảm 54 báo nhầm G1 nhưng bỏ sót thêm 34. F1 micro test cao hơn khoảng 0,23 điểm phần trăm khi tính trước khi làm tròn. Một seed chưa chứng minh chênh lệch nhỏ này ổn định. YOLO11n vẫn là mặc định do mAP50–95 validation cao nhất.
3. **Nêu giới hạn.** Mô hình tìm đúng nhiều G2 nhất là YOLO26n với 7/38 khung. Trong ma trận YOLO11n, 282/309 cặp đã khớp vị trí đúng lớp. Tỷ lệ này chỉ xét những vị trí đã ghép, còn 224 khung chuẩn chưa được ghép. Việc ghép có xét lớp ngay từ đầu có thể chọn cặp khác.
4. **Mở một lỗi.** Trong Ngưỡng và lỗi, chọn YOLO11n rồi chọn P079 ở dòng lệch biên của báo nhầm. Nét đứt là nhãn tham chiếu, nét liền là dự đoán chạy lại. Tâm ngắm lấy từ tọa độ trong lần chấm validation. Nhấn **Xem lại phân tích** để quay lại.

## Phạm vi số liệu

- Khóa V3 có 682 ảnh train, 197 validation và 112 test. Số được chấm lần lượt là 612, 179 và 106. Test có 533 khung tham chiếu. Ba nhóm được phân loại từ Void có sẵn. Nhãn một phần có thể làm tăng số báo nhầm. Kết quả này chưa xác lập hiệu quả trên kệ cửa hàng cụ thể.
- Bốn lượt chính dùng chính sách D, seed 42 và 30 epoch. Đường theo epoch dùng số trong nhật ký. Bảng train và validation dùng kết quả chấm lại checkpoint đã chọn. Ví dụ YOLO11n tại epoch 28 ghi 16,44% trong nhật ký và 16,41% khi chấm lại validation. A–D chỉ thăm dò trên YOLO11n trong 5 epoch mỗi lượt.
- Đồ thị ngưỡng lấy một tập con các điểm micro đã đo trên validation, giữ ngưỡng đã khóa. Đường nối chỉ giúp nhìn xu hướng. Các chỉ số hiện trên màn hình lấy tại điểm thực gần nhất. Đổi ngưỡng trên đồ thị giữ nguyên số lỗi trong bảng, API nhận diện và kết quả test. Mỗi phía FN và FP có thống kê riêng. Một nhầm nhóm có thể liên quan tới cả hai phía.
- Tốc độ trong bảng so sánh lấy từ 40 ảnh validation. Thời gian xử lý một ảnh trên web có thể khác. Tên sản phẩm, số lượng tồn và mức lấp đầy không thể suy ra từ các khung này.
- Không huấn luyện lại, sửa nhãn, thêm Void, thay checkpoint hay ghi đè báo cáo V2 hoặc V3. Hai API bổ sung chỉ đọc dữ liệu của V3. Tài liệu gốc nằm ở [bảng kết quả](POLICENTA_V3_RESULTS.md), [thử nghiệm A–D](POLICENTA_V3_TRIALS.md) và [báo cáo](../deliverables/v3/baseline_report.pdf).

## Kế hoạch tiếp theo theo thứ tự ưu tiên

| Ưu tiên | Việc tiếp theo | Điều kiện hoàn thành |
|---|---|---|
| 1 | Thử buổi bảo vệ trên máy chiếu và điện thoại thật | Kiểm tra xoay ảnh, chọn và tải ảnh trên thiết bị, chạm đúng khung khi phóng to, đọc được số ở cuối phòng. Ghi lại thiết bị, độ phân giải và lỗi. |
| 2 | Bổ sung chế độ trình chiếu cho giảng viên | Có thể chuyển bằng phím giữa một ca đúng, một ca bỏ sót và một ca nhầm nhóm trên validation. Phóng lớn chú giải và cặp số đang đối chiếu. Không tự động chọn lại ngưỡng. |
| 3 | Bổ sung thống kê độ ổn định | Đánh giá trên validation theo nhóm cảnh độc lập, hiển thị độ bất định nếu số nhóm đủ. Nếu làm lượt train mới, lập giao thức riêng trước khi chạy để tránh chọn theo test V3 đã xem. |
| 4 | Đánh giá một tập ảnh độc lập khi có nguồn phù hợp | Kiểm tra quyền sử dụng, tách trùng cảnh, đối chiếu quy ước Void và độ phủ nhãn. Báo cáo tách riêng với Policenta, không tự ghép ảnh vào V3. |

## Kiểm tra lại

Chạy trong thư mục gốc dự án khi máy chủ V3 đang ở cổng 8765. Các lệnh trình duyệt dùng Chrome ẩn với hồ sơ tạm trong dự án. Mỗi lần chạy tạo thư mục riêng trong `outputs/web_demo/policenta_v3`.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m unittest discover -s tests
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.web_v3_check --device cpu
$env:TEMP = (Resolve-Path '.\.cache\tmp').Path
$env:TMP = $env:TEMP
foreach ($mode in 'layout','flows','resilience','library','analysis') {
    node scripts/web-v3-browser.mjs 8765 $mode
    if ($LASTEXITCODE -ne 0) { throw "Lỗi kiểm tra $mode" }
}
```

### Kiểm tra ngày 13/12/2026

[Bản giao diện đang chạy](http://127.0.0.1:8765/?ui=20261213.7#kiem-tra) · [Ảnh chụp ở 1.528 × 738 px](../outputs/web_demo/policenta_v3/20261213042701550-layout/1528-inspection.png)

Màn hình rộng từ 1.220 px có thanh điều hướng bên trái và lối tắt đến các ảnh mẫu. Màn hình hẹp giữ điều hướng ngang ở đầu trang. Bốn nút chọn mô hình nằm trong phần **Mô hình nhận diện** ở cả hai bố cục. Trang HTML, CSS và JavaScript dùng `Cache-Control: no-store`. Các thẻ đã mở từ trước vẫn giữ trạng thái trong phiên cho đến khi chuyển trang hoặc tải lại.

- 97/97 kiểm thử tự động đạt. [Đối chiếu API trên CPU](../outputs/audits/web_v3_api__k8c5rpt/checks.json).
- Đã thử lại trên Chrome ở cổng 8765. [Phân tích và xuất CSV](../outputs/web_demo/policenta_v3/20261213042700854-analysis/analysis.json) · [Bố cục](../outputs/web_demo/policenta_v3/20261213042701550-layout/layout.json) · [Thư viện ảnh](../outputs/web_demo/policenta_v3/20261213042805208-library/gallery.json) · [Luồng nhận diện](../outputs/web_demo/policenta_v3/20261213042805553-flows/flows.json) · [Xử lý lỗi](../outputs/web_demo/policenta_v3/20261213042805198-resilience/resilience.json).
- [Kiểm tra kệ](../outputs/web_demo/policenta_v3/20261213042701550-layout/1440-inspection.png) · [Thư viện](../outputs/web_demo/policenta_v3/20261213042805208-library/1440-gallery.png) · [Baseline](../outputs/web_demo/policenta_v3/20261213042701550-layout/1440-experiments.png) · [Đọc theo mục tiêu](../outputs/web_demo/policenta_v3/20261213042700854-analysis/key-results.png) · [Đường học](../outputs/web_demo/policenta_v3/20261213042700854-analysis/learn-1440.png) · [Ngưỡng](../outputs/web_demo/policenta_v3/20261213042700854-analysis/errors-1440.png) · [P079](../outputs/web_demo/policenta_v3/20261213042700854-analysis/example.png).
- Đã thử các chiều rộng 320, 390, 768, 1.024, 1.220, 1.280, 1.440 và 1.528 px trên Chrome máy tính. Thư viện đã thử thêm 600 và 865 px. Chưa kiểm tra camera, cảm ứng trên điện thoại thật hay máy chiếu.
