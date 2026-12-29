# PS MART Shelf AI · Hướng dẫn trình diễn ngày 14/12/2026

**Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng**

Mở **[Kiểm tra kệ](http://127.0.0.1:8767/#kiem-tra)** trên máy chạy ứng dụng. Bản mới có tiêu đề **Giám sát kệ hàng** và thanh điều hướng xanh đậm. Màn hình rộng có sáu ảnh mẫu ở bên trái. Trên điện thoại, chạm **Ảnh mẫu** để mở thư viện. Khi chưa tự lưu ảnh, lịch sử trống. Không cần đăng nhập.

## Khởi động

Từ PowerShell tại thư mục gốc dự án trên ổ D, chạy lệnh sau nếu máy chủ chưa chạy. Để cửa sổ mở trong buổi trình diễn. Dùng Ctrl+C để dừng máy chủ do chính cửa sổ đó chạy.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.shelf_monitor --port 8767 --device auto
```

Bản cũ vẫn ở [cổng 8765](http://127.0.0.1:8765/). Nếu cần mở lại bản cũ, dùng `& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.v31.web --port 8765 --device auto`. Hai bản sử dụng cùng các tệp mô hình đã xác minh. Chỉ bản 8767 có lịch sử. Không khởi động thêm bản thứ hai trên cổng đang dùng.

## Trình diễn trong 90 giây

| Thời gian | Thao tác và điều cần giải thích |
|---|---|
| 0–25 giây | Chọn ảnh kệ hoặc tìm **P087** trong **Ảnh mẫu**. Nếu dùng P087, nói rõ đây là ảnh validation Policenta. Giữ YOLO11n V3.1, bấm **Rà G1** để phóng to khung chưa rà, xem ảnh cắt và bấm **Cần kiểm tra** hoặc **Báo nhầm**. G2 và G3 để tham khảo. |
| 25–45 giây | Bấm **Lưu lượt kiểm tra**, nhập mã kệ và ghi chú rồi xác nhận. Chọn **Xem lượt đã lưu**, tải lại trang. Giới thiệu ảnh, ngưỡng và các quyết định G1 được mở từ SQLite. |
| 45–65 giây | Chọn **In phiếu / Lưu PDF** và xem trước A4. Nếu có hai lượt hợp lệ, vào **Lịch sử**, chọn hai ô ở cuối dòng và **So sánh hai lần kiểm tra**. Nếu chỉ có ảnh mẫu, chuyển sang **Đối chiếu mô hình** và so sánh trên một ảnh. |
| 65–90 giây | Vào [Thực nghiệm](http://127.0.0.1:8767/#so-sanh), mở **Cách đọc kết quả**. Chọn YOLO11s. Trên test lịch sử, V3.1 phát hiện thêm 25 khung G1 đúng và báo nhầm thêm 40. Giải thích tác động tới khối lượng rà ảnh. |

SSDLite320 là mốc mặc định cho so sánh detector. [Đối chứng V3.1](http://127.0.0.1:8767/#doi-chung) dùng E0 làm mốc huấn luyện lại và so với E2a trên validation. Đọc riêng kết quả ba seed của YOLO11n và bảng bốn mô hình seed 42. YOLO11n được chọn theo validation trước khi mở test. Đối chiếu V3 → V3.1 dùng test lịch sử. Với YOLO11s, TP/FP/FN của G1 lần lượt đổi từ 181/57/168 thành 206/97/143. Chênh lệch mAP50–95 toàn bộ lớp bằng (0,1486460659373083 − 0,13833437305282126) × 100 ≈ **+1,03 điểm phần trăm**. Chỉ số này không phải tỷ lệ ảnh nhận đúng. [Báo cáo đã khóa](POLICENTA_V31_RESULTS.md).

## Dùng với ảnh của bạn

- **Rà tiếp** phóng tới khung G1 chưa rà. Vòng tiến độ đếm số khung đã có quyết định. Nhấn **Chưa rà**, **Cần kiểm tra** hoặc **Báo nhầm** để lọc và nhấn lần nữa để gỡ lọc.

- Chọn **Chọn từ máy**, kéo thả ảnh hoặc dùng **Chụp ảnh** ở giao diện nhỏ. Dùng JPG, PNG, WebP tĩnh, tối đa 12 MiB, 24 triệu pixel và mỗi cạnh từ 32 px. Nếu tệp HEIC bị từ chối, hãy chuyển sang JPG. Tự rà góc chụp, ánh sáng và vật che.
- Mã kệ do người dùng nhập. Dùng đúng cùng mã, kể cả chữ hoa và chữ thường. Chỉ lưu khi xác nhận. Máy chủ giữ tạm kết quả tối đa 20 phút, có thể loại sớm khi vượt 64 kết quả hoặc 96 MiB bộ nhớ ảnh. Khi hết hạn hãy chọn **Phân tích lại**. Thay đổi quyết định sau khi lưu không ghi đè phiếu cũ.
- Ảnh xem lại đúng chiều, ảnh nhỏ và dữ liệu lưu chung trong `runtime/shelf_monitor/inspections.sqlite3`. Tệp sinh khi ghi lượt đầu. [Lịch sử](http://127.0.0.1:8767/#lich-su) tách **Ảnh tải lên** và **Minh họa Policenta**. Chọn đúng nguồn, tìm mã kệ, mở phiếu, bấm **Xóa lượt** rồi xác nhận để xóa lượt và ảnh trong SQLite. Thao tác này không xóa tệp người dùng đã chọn, ảnh nguồn hay bản PDF đã tải.
- Mỗi lượt hiển thị giờ nhận diện ở Việt Nam và lưu riêng thời điểm ghi phiếu. Khi so sánh, ảnh trước và ảnh sau có hệ tọa độ riêng. Số thứ tự khung chỉ dùng trong một kết quả. Chỉ đối chiếu trực quan khi khác mô hình, phiên bản hoặc ngưỡng. Tệp trùng được cảnh báo. Hai ảnh Policenta khác mã không thể ghép thành một cặp.
- Đây là giám sát định kỳ bằng ảnh trên localhost. Chưa tự xác minh mã kệ, căn chỉnh hai ảnh, nhận diện SKU hoặc đo tồn kho. Giảm số G1 chưa chứng minh đã bổ sung hàng. Không phát hiện G1 vẫn cần kiểm tra thủ công. Không có camera liên tục hay chia sẻ mạng. Chưa kiểm chứng camera điện thoại thật hoặc một cặp ảnh cửa hàng chụp cùng kệ qua hai thời điểm.

## Bằng chứng kiểm thử

| Hạng mục | Kết quả |
|---|---|
| Python | [Trước nâng cấp](../outputs/web_demo/shelf_monitor/20261214_run01/full_suite_1797197308020263600.log) đạt 132/132. [Sau nâng cấp](../outputs/web_demo/shelf_monitor/20261214_run01/full_suite_1797198133556457500.log) đạt **140/140**, 0 lỗi, 0 bỏ qua. Tám ca mới dùng dữ liệu cô lập, có trường hợp giả lập lỗi lưu và thiếu mô hình. |
| API và khởi động lại | [Hai phiên CPU độc lập](../outputs/web_demo/shelf_monitor/20261214_run01/api_restart.json) mở lại P087 cùng ảnh trắng 0 khung, giữ nội dung ảnh, khung và quyết định. Kiểm tra EXIF, lỗi ảnh, quá dung lượng, lưu trùng và hết hạn. |
| Chrome và mô hình thật | [P087 trên bốn mô hình × hai phiên bản](../outputs/web_demo/policenta_v31/20261213220153366-study/audit.json), [bố cục](../outputs/web_demo/policenta_v3/20261213220251121-layout/layout.json), [thư viện 197 ảnh](../outputs/web_demo/policenta_v3/20261213214929282-library/gallery.json), [zoom, chọn khung, tải tệp và lọc](../outputs/web_demo/policenta_v3/20261213220345612-flows/flows.json). [Ca lỗi V3](../outputs/web_demo/shelf_monitor/20261213214532824-resilience/resilience.json) giả lập thiếu một checkpoint, mất kết nối và phản hồi muộn trong trình duyệt. |
| Lịch sử và so sánh | [Lưu, tải lại, in, xóa và hai mô hình trên P087](../outputs/web_demo/shelf_monitor/20261213220250026-history-IoeHTi/audit.json). [Hai tệp trơn khác nhau, đảo thứ tự chọn, chuyển bên trên điện thoại, khác mã kệ và 0 khung](../outputs/web_demo/shelf_monitor/20261213220251026-edge-AiB5qy/audit.json). Ảnh trơn là đầu vào kiểm thử, không dùng để đánh giá chất lượng mô hình. |
| Biểu đồ | [Kiểm tra bảng từ dữ liệu gốc và chặn kết quả phiên bản cũ](../outputs/web_demo/shelf_monitor/20261213220347980-baseline-8767/audit.json). Ảnh người dùng không tham gia thống kê nghiên cứu. |
| Bảo toàn | [Đối chiếu SHA-256](../outputs/web_demo/shelf_monitor/20261214_run01/handoff-check.json) khớp 81/81 tệp bàn giao và 5/5 khóa, hồ sơ trước và sau. Lệnh `-m src.psmart.v31 verify` xác minh thành công bằng chứng lịch sử và các lượt phát triển đã đăng ký. Hồ sơ ghi 48.561 tệp. Không huấn luyện, không suy luận lại test, không sửa ảnh, Void, ngưỡng hay kết quả V2/V3/V3.1. |

**Ảnh trình diễn** · [Rà nhanh trên 9 kích thước](../outputs/web_demo/shelf_monitor/20261213220347278-review-queue-8767/audit.json) · [Tiến độ sau khi rà một khung](../outputs/web_demo/shelf_monitor/20261213220347278-review-queue-8767/checked.png) · [Trước nâng cấp](../outputs/web_demo/shelf_monitor/20261213213535508-review-8765/1366-inspection.png) · [Kiểm tra 1440 × 900](../outputs/web_demo/shelf_monitor/20261213220250026-history-IoeHTi/1440-inspection.png) · [Điện thoại 390 × 844](../outputs/web_demo/shelf_monitor/20261213220250026-history-IoeHTi/390-inspection.png) · [Hai lượt 1366 × 768](../outputs/web_demo/shelf_monitor/20261213220250026-history-IoeHTi/1366-pair.png) · [Bảng giải thích](../outputs/web_demo/shelf_monitor/20261213220347980-baseline-8767/v31-1366-baseline.png).

**Phiếu thử** · [P087](../outputs/web_demo/shelf_monitor/20261213220250026-history-IoeHTi/P087-inspection.pdf) · [0 khung](../outputs/web_demo/shelf_monitor/20261213220251026-edge-AiB5qy/zero-detections.pdf). Mỗi phiếu thử một trang A4 dọc. Ghi chú chứa ký tự HTML trong phiếu P087 dùng để xác nhận nội dung được hiển thị nguyên văn.

## Kiểm tra lại khi cần

Chạy từ thư mục dự án. Dùng cổng 8768 cho thử ghi dữ liệu với một tên QA riêng. Các kịch bản ghi lịch sử sẽ từ chối cơ sở dữ liệu chính. Không dùng cổng QA để trình diễn.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m unittest discover -s tests
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.shelf_monitor --port 8768 --device auto --qa-dir demo_check_01
```

Khi cả 8767 và 8768 đã chạy, mở PowerShell thứ hai tại cùng thư mục.

```powershell
$env:TEMP = (Resolve-Path '.cache/tmp').Path
$env:TMP = $env:TEMP
node scripts/web-v31-check.mjs 8767
node scripts/web-v3-browser.mjs 8767 layout
node scripts/web-v3-browser.mjs 8768 flows
node scripts/web-v3-browser.mjs 8768 library
node scripts/web-shelf-queue-check.mjs 8767
node scripts/web-shelf-baseline-check.mjs 8767
node scripts/web-shelf-monitor-check.mjs 8768
node scripts/web-shelf-edge-check.mjs 8768
```

Cổng 8768 dùng SQLite riêng dưới `runtime/shelf_monitor/qa/demo_check_01/`. Sau thử nghiệm, dừng máy chủ QA bằng Ctrl+C ở cửa sổ của nó. Các kịch bản tạo ảnh và báo cáo riêng dưới `outputs/web_demo/`.

Hướng trình bày tham khảo [Purity UI](https://www.creative-tim.com/product/purity-ui-dashboard), [thư viện dashboard của Figma](https://www.figma.com/templates/dashboard-designs/) và [Car Cheq](https://www.dotera.co/case-studies/car-cheq-inspection-ui) cho điều hướng, bảng lịch sử và trình tự rà ảnh. Hai tệp Community không mở được trực tiếp trong phiên. Không đưa ảnh dự án lên Figma.
