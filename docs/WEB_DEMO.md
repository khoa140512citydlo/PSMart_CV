# PS MART Shelf AI · Kiểm tra ảnh kệ

## Trình diễn song song V3 và V3.1

[Kiểm tra kệ](http://127.0.0.1:8765/?training=v31#kiem-tra) · [Cùng ảnh, bốn mô hình](http://127.0.0.1:8765/?training=v31#doi-chieu-anh) · [Đối chứng V3 và V3.1](http://127.0.0.1:8765/?training=v31#doi-chung) · [Chọn V3](http://127.0.0.1:8765/?training=v3#kiem-tra)

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.v31.web --port 8765 --device auto
```

1. Mở P087, chọn YOLO11n. Bật nhãn tham chiếu và đổi giữa hai bản. V3.1 thay đổi quy trình huấn luyện, giữ nguyên dữ liệu và Void. Chỉ G1 gợi ý kiểm tra.
2. Mở **Đối chiếu ảnh**, chọn cả bốn mô hình. Trong **Kết quả thực nghiệm**, giải thích vai trò của SSDLite320 làm mốc giữa các mô hình.
3. Chọn **Đối chứng V3.1**. Trên validation, E0 là mốc huấn luyện lại và E2a thêm warmup ba epoch. Chọn Test và YOLO11s để phân tích 25 G1 tìm thêm cùng 40 báo nhầm tăng thêm. Quay lại YOLO11n để thấy đánh đổi theo hướng ngược lại.
4. Kết thúc ở bảng ba seed. Giữ YOLO11n theo quyết định có trước test. [Đọc kết quả và giới hạn](POLICENTA_V31_RESULTS.md) · [Kiểm tra máy chủ](POLICENTA_V31_RUNBOOK.md).

Phần dưới là hướng dẫn riêng cho web V3 ban đầu.

---

## Trình diễn V3 trên máy tính

[Kiểm tra kệ](http://127.0.0.1:8765/#kiem-tra) · [Đối chiếu ảnh](http://127.0.0.1:8765/#doi-chieu-anh) · [Kết quả thực nghiệm](http://127.0.0.1:8765/#so-sanh)

Mở PowerShell ở gốc dự án trên ổ D. Lệnh dưới đây chỉ cần khi máy chủ chưa chạy. Bản mặc định dùng YOLO11n theo điểm validation. Cả bốn mô hình dùng cùng ảnh và khóa V3. Đổi lựa chọn trong **Mô hình nhận diện** để suy luận lại, giữ điểm soi trên ảnh.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.web_demo --dataset policenta_void_3class_v3 --port 8765
```

### Phân tích baseline V3

[So sánh mô hình](http://127.0.0.1:8765/#so-sanh) · [Quá trình học](http://127.0.0.1:8765/#qua-trinh-hoc) · [Ngưỡng và lỗi](http://127.0.0.1:8765/#nguong-va-loi) · [Kế hoạch và kiểm thử](PLAN_WEB_BASELINE.md)

Mở **Cách đọc** để xem công thức và ví dụ theo mô hình. Trong **Baseline**, chọn một thanh hoặc tên trong bảng để xem nhận xét. Đổi mốc ở **Mốc so sánh**. Phần **Đọc kết quả theo mục tiêu** dưới bảng liên kết đến từng biểu đồ.

Trong **Quá trình học**, chọn một epoch để đọc điểm của cả bốn mô hình. Trong **Ngưỡng và lỗi**, kéo thanh hoặc dùng phím mũi tên để xem các điểm đã đo trên validation. Chọn **Về mốc** để quay lại ngưỡng đã khóa. Chọn một mã ảnh trong bảng phân tích lỗi để soi đúng vị trí và mô hình. Nhãn nét đứt lấy từ Void gốc đã rà.

Nút tải dưới ảnh xuất toàn bộ dự đoán của mô hình đang dùng và trạng thái rà G1 trong phiên. Trong phần thực nghiệm, CSV theo số liệu của bảng hoặc biểu đồ đang mở. PDF và PNG giữ nguyên báo cáo gốc.

### Kiểm tra ngày 13/12/2026

[Bản giao diện đang chạy](http://127.0.0.1:8765/?ui=20261213.7#kiem-tra) · [Ảnh chụp ở 1.528 × 738 px](../outputs/web_demo/policenta_v3/20261213042701550-layout/1528-inspection.png)

Màn hình rộng từ 1.220 px có thanh điều hướng bên trái và lối tắt đến các ảnh mẫu. Màn hình hẹp giữ điều hướng ngang ở đầu trang. Bốn nút chọn mô hình nằm trong phần **Mô hình nhận diện** ở cả hai bố cục. Trang HTML, CSS và JavaScript dùng `Cache-Control: no-store`. Các thẻ đã mở từ trước vẫn giữ trạng thái trong phiên cho đến khi chuyển trang hoặc tải lại.

- 97/97 kiểm thử tự động đạt. [Đối chiếu API trên CPU](../outputs/audits/web_v3_api__k8c5rpt/checks.json).
- Đã thử lại trên Chrome ở cổng 8765. [Phân tích và xuất CSV](../outputs/web_demo/policenta_v3/20261213042700854-analysis/analysis.json) · [Bố cục](../outputs/web_demo/policenta_v3/20261213042701550-layout/layout.json) · [Thư viện ảnh](../outputs/web_demo/policenta_v3/20261213042805208-library/gallery.json) · [Luồng nhận diện](../outputs/web_demo/policenta_v3/20261213042805553-flows/flows.json) · [Xử lý lỗi](../outputs/web_demo/policenta_v3/20261213042805198-resilience/resilience.json).
- [Kiểm tra kệ](../outputs/web_demo/policenta_v3/20261213042701550-layout/1440-inspection.png) · [Thư viện](../outputs/web_demo/policenta_v3/20261213042805208-library/1440-gallery.png) · [Baseline](../outputs/web_demo/policenta_v3/20261213042701550-layout/1440-experiments.png) · [Đọc theo mục tiêu](../outputs/web_demo/policenta_v3/20261213042700854-analysis/key-results.png) · [Đường học](../outputs/web_demo/policenta_v3/20261213042700854-analysis/learn-1440.png) · [Ngưỡng](../outputs/web_demo/policenta_v3/20261213042700854-analysis/errors-1440.png) · [P079](../outputs/web_demo/policenta_v3/20261213042700854-analysis/example.png).
- Đã thử các chiều rộng 320, 390, 768, 1.024, 1.220, 1.280, 1.440 và 1.528 px trên Chrome máy tính. Thư viện đã thử thêm 600 và 865 px. Chưa kiểm tra camera, cảm ứng trên điện thoại thật hay máy chiếu.

### Kịch bản 60 giây

| Thời gian | Thao tác và lời trình bày |
|---|---|
| 0–12 giây | Mở P087 bằng YOLO11n. Mô hình dự đoán 8 khung, gồm 3 G1 và 5 G3. Chọn G1 số 2 ở hàng chai xanh. |
| 12–24 giây | Bật **Nhãn tham chiếu**. Ảnh có 9 nhãn và 4 vùng bỏ qua. Chọn **Cần kiểm tra** rồi **Hoàn tác**. Chỉ G1 dùng để gợi ý kiểm tra. |
| 24–36 giây | Mở **Đối chiếu ảnh**. Phóng to cùng vị trí trên hai ảnh, xem ảnh cắt, chuyển qua A/B rồi hiển thị cả bốn mô hình. Số khung có thể khác nhau. |
| 36–46 giây | Trở về **Kiểm tra kệ**, chọn P041. YOLO11n không trả khung nào dù có một G1 chuẩn. Đây là ví dụ bỏ sót. Chưa phát hiện vùng trống không chứng minh kệ đầy. |
| 46–60 giây | Mở **Kết quả thực nghiệm**. YOLO11n tìm đúng 108/201 G1 hẹp. Mở ma trận để phân biệt 282/309 cặp đúng lớp với 224 vị trí bị bỏ sót. Nêu giới hạn của G2 và nhãn một phần. |

### Kiểm chứng các lượt trước

- [API và đối chiếu tệp báo cáo](../outputs/audits/web_v3_api_u980zkkt/checks.json). Kiểm tra bốn mô hình với P087, P041, P002, tải sáu PNG và hai PDF. Thư viện 197 ảnh lấy từ validation. P002 có hai vùng bỏ qua, ảnh không chấm.
- [Chrome ở 1.440, 1.024, 768, 390 và 320 px](../outputs/web_demo/policenta_v3/20261212232240952-layout/layout.json) · [Ảnh màn hình chính](../outputs/web_demo/policenta_v3/20261212232240952-layout/1440-inspection.png) · [Bố cục 390 px](../outputs/web_demo/policenta_v3/20261212232240952-layout/390-inspection.png) · [Lưới bốn mô hình](../outputs/web_demo/policenta_v3/20261212232240952-layout/all.png). Chưa thử camera hoặc thao tác cảm ứng trên điện thoại thật.
- [Luồng trên cổng 8765](../outputs/web_demo/policenta_v3/20261212232514028-flows/flows.json). Kiểm tra ảnh tải lên, ảnh có EXIF, ảnh hỏng, đổi mô hình, lọc nhóm, phím tắt, đồng bộ phóng to, ảnh cắt, G1 và hoàn tác. [P087 có hai khung chồng số 4 và 6 của YOLO26n](../outputs/web_demo/policenta_v3/20261212232514028-flows/overlap.png) · [Vùng bỏ qua](../outputs/web_demo/policenta_v3/20261212232514028-flows/ignored.png) · [Ma trận 3 × 3](../outputs/web_demo/policenta_v3/20261212232514028-flows/confusion.png).
- [P092 có dự đoán cả ba lớp](../outputs/web_demo/policenta_v3/20261212232919047-flows/p092.png). YOLO11n trả 12 khung, trong đó có 9 G1. [Kiểm tra quyền đánh dấu](../outputs/web_demo/policenta_v3/20261212232919047-flows/flows.json) xác nhận chọn G2 số 6 hoặc G3 số 7 đều ẩn thao tác và không thay đổi tiến độ rà G1. Ảnh nền trơn dùng thử EXIF và định dạng tệp được tạo trong thư mục kiểm thử riêng.
- [Kiểm thử lỗi mô phỏng trong trình duyệt](../outputs/web_demo/policenta_v3/20261212232323992-resilience/resilience.json). Thiếu checkpoint, mất kết nối, thử lại và phản hồi cũ đến muộn được tạo bằng mã kiểm thử. Không sửa checkpoint và không dùng dự đoán giả làm kết quả.
- Thời gian ở màn hình kiểm tra kệ là từng lượt xử lý thực tế. Xem [bảng so sánh chuẩn](POLICENTA_V3_RESULTS.md) với cùng 40 ảnh để so tốc độ. [PDF V3](../deliverables/v3/baseline_report.pdf) · [Lệnh chạy và kiểm tra](POLICENTA_V3_RUNBOOK.md).

### Xem lại V2

Đã thử lệnh này và xác nhận API tải đủ bốn mô hình V2. Máy chủ thử V2 đã đóng. Dùng [cổng 8767](http://127.0.0.1:8767/) khi cần chạy song song với V3. Dữ liệu, checkpoint, báo cáo năm lớp và cấu hình chọn lượt V2 được giữ riêng.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.web_demo --dataset policenta_void_g1_g5_v2 --port 8767
```

---

## Hồ sơ lịch sử V2 và các phiên bản trước

Các mô tả và số đo từ đây trở xuống phản ánh trạng thái tại thời điểm ghi nhận. Dùng hướng dẫn V3 ở đầu trang cho phiên bản hiện tại.

Mở [Kiểm tra kệ](http://127.0.0.1:8767/#kiem-tra), [Đối chiếu ảnh](http://127.0.0.1:8767/#doi-chieu-anh) hoặc [Kết quả thực nghiệm](http://127.0.0.1:8767/#so-sanh). Điều hướng và nút quay lại giữ ảnh, mô hình và điểm soi trong cùng trang. Mở thẳng báo cáo sẽ không khởi chạy nhận diện.

Nếu máy chủ chưa chạy, mở PowerShell ở thư mục gốc dự án trên ổ D và chạy lệnh sau.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.web_demo --dataset policenta_void_g1_g5_v2 --port 8767
```

Khi dựng lại môi trường, dùng `.venv` của dự án đã có các gói huấn luyện. Chỉ cài phần web nếu còn thiếu.

```powershell
& '.\scripts\project-python.ps1' -B -m pip install --index-url https://pypi.org/simple -r requirements-web.txt
& '.\scripts\project-python.ps1' -B -m pip check
```

Máy chủ mặc định chỉ nghe trên máy này. Muốn thử từ điện thoại trong mạng riêng tin cậy, khởi chạy với `--dataset policenta_void_g1_g5_v2 --host 0.0.0.0 --port 8767` rồi mở `http://<IPv4-của-máy-tính>:8767`. Dùng ảnh mẫu để thử. Bản demo chưa có xác thực hay HTTPS. Nút máy ảnh mở đầu vào tệp với `capture="environment"` trên thiết bị hỗ trợ.

## Kịch bản demo 60 giây

| Thời gian | Thao tác và điều cần nói |
|---|---|
| 0–12 giây | Mở **Kiểm tra kệ**. P087 thuộc validation Policenta, được phân tích tự động bằng YOLO11n. Chọn dòng G1 số 2, khe hẹp giữa các hộp màu xanh. |
| 12–24 giây | Bật **Nhãn tham chiếu**. Nét liền là dự đoán, nét đứt là nhãn từ Void có sẵn. Bấm **Cần kiểm tra** rồi **Hoàn tác** để minh họa quyết định của người rà. Tắt lớp tham chiếu. |
| 24–40 giây | Đổi sang YOLO26n. Điểm soi vẫn ở khe vừa chọn. Bấm vào khe và xem hai khung G1 số 3 và 4. Mở **Đối chiếu ảnh**. Hai ảnh cắt cùng tọa độ giải thích vì sao hai khung có thể chỉ cùng một vị trí. |
| 40–52 giây | Mở **Kết quả thực nghiệm**. Chọn mốc YOLO11n. Trong 147 khe G1 hẹp, YOLO11n tìm được 68 và YOLO26n tìm được 63. Trên toàn bộ G1, YOLO11n bỏ sót ít nhất, SSDLite320 báo nhầm ít nhất nhưng bỏ sót nhiều nhất. |
| 52–60 giây | Chọn **Tốc độ**. YOLO26n có trung vị từ tệp tới khung thấp nhất, 16,99 ms, nhưng p90 cao nhất, 47,75 ms. Kết quả trên Policenta cần được kiểm tra thêm tại cửa hàng. |

Các số khung trên áp dụng cho P087 và checkpoint hiện có. Trang đọc dữ liệu từ API mỗi khi phân tích. Có thể mở lại P087 bằng **Thử ảnh mẫu**. Để trình bày hai mô hình theo thứ tự YOLO11n rồi YOLO26n, mở thẳng **Đối chiếu ảnh** sau khi chọn khe bằng YOLO11n.

## Chọn mô hình

Web dùng lựa chọn mặc định từ `/api/model`, hiện là YOLO11n. Mỗi mô hình có ngưỡng riêng đã chọn trên validation. Web đọc ba checkpoint ban đầu và kiểm tra thêm `outputs/train/policenta_yolo26n_web.json`. Trường `run` trỏ tới thư mục huấn luyện YOLO26n. Có thể chỉ định bằng `--yolo26-run`. Chỉ những lượt hoàn chỉnh có cấu hình, lớp, dữ liệu và mã băm phù hợp mới sẵn sàng. Lượt smoke và pilot không được dùng.

- **Kiểm tra kệ** nhận tệp JPG, PNG, WebP tĩnh, tối đa 12 MiB và 24 triệu pixel, mỗi cạnh từ 32 px. Có thể tải, kéo thả hoặc chụp ảnh. Ảnh chỉ được xử lý trong bộ nhớ trên trình duyệt và máy chủ của dự án. Thư viện tìm theo mã hoặc tên trong 197 ảnh validation, 12 ảnh mỗi trang. Tập test chỉ dùng cho báo cáo.
- Mỗi dòng có số khung, ảnh cắt, lớp và điểm tin cậy. **G1** Trống thật, **G2** Hở giữa, **G3** Hở trên, **G4** Nghi vơi, **G5** Nghi vơi sâu. Số khung thuộc riêng từng mô hình. Chọn trên ảnh để tìm dòng, chọn dòng để soi gần. Có thể chọn nhiều nhóm, lọc trạng thái G1, sắp theo vị trí, số, lớp hoặc điểm. Số hiển thị có dạng số đang thấy / tổng số. Bộ lọc chỉ tác động lên phần hiển thị.
- **Cần kiểm tra**, **Báo nhầm** và **Hoàn tác** chỉ áp dụng cho G1. Quyết định gắn với ảnh và mô hình trong bộ nhớ của trang, mất khi tải lại và không sửa nhãn. Không suy ra tồn kho, diện tích trống hay kệ đầy từ các khung. Tính năng này chưa xác định được SKU hoặc vị trí bày sai.
- **Nhãn tham chiếu** chỉ có trên ảnh mẫu, khung nét đứt có tiền tố TC. Vạch chéo là vùng bỏ qua. Ảnh không chấm được báo riêng. API `/api/samples/{code}/reference` tra manifest validation và nhãn G1–G5 đã khóa. Có 1.159 nhãn, 135 Void bỏ qua và 11 ảnh bỏ qua toàn ảnh. Không tạo thêm Void và không tự chấm đúng sai trên từng ảnh.
- **Đối chiếu ảnh** có chế độ song song, A/B và lưới tất cả mô hình sẵn sàng. Trên điện thoại, mở nút tùy chỉnh bên phải để chọn cặp, nhóm và lớp hiển thị. Chạm một điểm hoặc một khung để xem các ảnh cắt cùng tọa độ. Số **Khung G1** đếm cả các dự đoán chồng nhau. Nếu có lỗi, chỉ bấm **Thử lại** ở mô hình đó. Các kết quả đã có trên ảnh hiện tại được giữ trong phiên.
- Kéo ảnh khi phóng to, chụm hai ngón hoặc dùng con lăn sau khi chọn vùng xem. Dùng `+`, `−`, `Home` để về toàn kệ, `F` để mở rộng vùng xem trong trang, `Esc` để thoát. Khi vùng xem có tiêu điểm, giữ `Space` xem ảnh gốc. Dùng `A` và `B` để đổi nhanh khi đối chiếu. Mở dấu hỏi trên thanh điều hướng để tra phím tắt.

## Kết quả thực nghiệm

Bảng sau lấy từ [sổ thực nghiệm](EXPERIMENTS.md#so-sánh-chính-thức-trên-policenta-g1g5) và [báo cáo bốn mô hình](../deliverables/yolo26n/baseline_report.pdf). Tập test Policenta G1–G5 có 112 ảnh, chấm 111 ảnh với 292 khung G1. Khe hẹp có cạnh ngắn dưới 32 px khi quy cạnh dài ảnh về 640 px. Thời gian tệp tới khung đo trên cùng 40 ảnh validation, RTX 4060 Laptop, FP32, batch 1. Thời gian ở màn hình xem ảnh là của một lượt suy luận riêng, có thể bị ảnh hưởng bởi làm nóng.

| Mô hình | Đầu vào | G1 hẹp đúng | Bỏ sót G1 | Báo nhầm G1 | Trung vị | P90 |
|---|---|---|---|---|---|---|
| SSDLite320 | 320 px | 10/147 | 245 | 54 | 25,22 ms | 26,38 ms |
| YOLO11n | 640 px | 68/147 | 136 | 100 | 26,42 ms | 37,56 ms |
| YOLO11s | 640 px | 58/147 | 150 | 75 | 22,66 ms | 31,44 ms |
| YOLO26n | 640 px | 63/147 | 139 | 108 | 16,99 ms | 47,75 ms |

Sáu mục gồm tổng quan, chất lượng, từng nhóm, lỗi G1, ma trận nhầm lẫn và tốc độ. Bấm vào tên cột để sắp xếp, chọn mô hình hoặc một ô ma trận để xem chi tiết. Mốc mặc định là SSDLite320. Chênh lệch dùng điểm phần trăm, số khung hoặc ms. Ma trận chỉ chứa cặp ghép theo vị trí với IoU ≥ 0,50 trước khi xét lớp. Xem **Lỗi G1** để tính cả các khung không ghép được. PNG tải biểu đồ gốc của chủ đề, PDF tải toàn bộ báo cáo đã lưu.

API chỉ đọc `/api/experiments` kiểm tra phiên bản, danh sách ảnh, ngưỡng, checkpoint, kích thước đầu vào và điều kiện đo. [Metadata của báo cáo mở rộng](../deliverables/yolo26n/metadata.json) liên kết hai lượt huấn luyện. Khi chỉ có bộ ba mô hình hợp lệ, trang dùng dữ liệu của bộ ba. Tệp đo tốc độ cũ của bộ ba chưa có mã băm checkpoint riêng, được kiểm tra theo lượt huấn luyện, ngưỡng và danh sách ảnh. Giá trị đo bị thiếu hiện **Chưa đo**. Không dùng test để hiệu chỉnh ngưỡng.

## Kiểm thử và giới hạn

Ngày 13/12/2026, đã chạy giao diện trên Chrome với máy chủ FastAPI cục bộ. Bản cũ có phần đầu trang cao, các dòng cùng lớp khó phân biệt, phải cuộn qua nhiều ảnh khi so mô hình trên màn hình hẹp và chữ trong biểu đồ PNG khó đọc. Bản mới dùng ảnh cắt gắn số, hai vùng xem đồng bộ, chuyển A/B và biểu đồ kèm bảng số.

| Màn hình | Desktop 1440 × 900 | Chrome 390 × 844 |
|---|---|---|
| Kiểm tra kệ | [Trước](../outputs/web_demo/inspection_20261213_v2/before/1440-inspection.png) · [Sau](../outputs/web_demo/inspection_20261213_v2/after/1440-inspection.png) | [Trước](../outputs/web_demo/inspection_20261213_v2/before/390-inspection.png) · [Sau](../outputs/web_demo/inspection_20261213_v2/after/390-inspection.png) |
| Đối chiếu ảnh | [Trước](../outputs/web_demo/inspection_20261213_v2/before/1440-compare.png) · [Sau](../outputs/web_demo/inspection_20261213_v2/after/1440-compare.png) | [Trước](../outputs/web_demo/inspection_20261213_v2/before/390-compare.png) · [Sau](../outputs/web_demo/inspection_20261213_v2/after/390-compare.png) |
| Kết quả thực nghiệm | [Trước](../outputs/web_demo/inspection_20261213_v2/before/1440-experiments.png) · [Sau](../outputs/web_demo/inspection_20261213_v2/after/1440-experiments.png) | [Trước](../outputs/web_demo/inspection_20261213_v2/before/390-experiments.png) · [Sau](../outputs/web_demo/inspection_20261213_v2/after/390-experiments.png) |

- **Chạy thật.** P087 trả lần lượt 5, 7, 3 và 7 khung cho SSDLite320, YOLO11n, YOLO11s và YOLO26n. Chọn riêng được cặp G1 số 3/4 và cặp G3/G4 số 6/7 của YOLO26n. Đã chuyển nhanh giữa các mô hình, lọc nhiều nhóm, sắp xếp, lọc rỗng, đánh dấu và hoàn tác G1, giữ ảnh gốc, kiểm tra P041, P015 và P009, ảnh tải lên, kéo thả và tệp hỏng. Ảnh EXIF và ảnh ngang dùng tệp kiểm thử tạo riêng. Sai lệch lớn nhất khi so góc khung hiển thị với API dưới 0,04 CSS px. Đây là phép kiểm tra giao diện, độ chính xác của detector được báo cáo riêng. [Nhật ký](../outputs/web_demo/inspection_20261213_v2/flows.json) · [Chọn khe](../outputs/web_demo/inspection_20261213_v2/after/selected.png) · [Khung chồng](../outputs/web_demo/inspection_20261213_v2/after/overlap-3.png) · [Vùng bỏ qua](../outputs/web_demo/inspection_20261213_v2/after/ignored.png) · [Nhãn tham chiếu](../outputs/web_demo/inspection_20261213_v2/after/reference.png) · [Ảnh cắt](../outputs/web_demo/inspection_20261213_v2/after/linked-crops.png) · [Bốn mô hình](../outputs/web_demo/inspection_20261213_v2/after/all.png)
- **Kích thước và thao tác.** Ở 1.440, 1.024, 768, 390 và 320 px, cả ba màn hình không tràn ngang. Kiểm tra kích thước nút, điều hướng và bộ chọn đang hiện ở trạng thái chính, tối thiểu 44 × 44 px. Kiểm tra Tab, Escape, giảm chuyển động và độ tương phản chữ trên nền màu đọc được bằng CSS, thấp nhất 5,22:1 trong các mẫu đã đo. [Bố cục](../outputs/web_demo/inspection_20261213_v2/layout.json) · [Tương phản](../outputs/web_demo/inspection_20261213_v2/contrast.json) · [Tiêu điểm và đồng bộ](../outputs/web_demo/inspection_20261213_v2/focus-check.json)
- **Mô phỏng có kiểm soát.** Chrome giả lập cảm ứng để thử chọn vùng chồng và thu phóng hai ngón. Tình huống thiếu YOLO26n, lỗi một lần của SSDLite320 và phản hồi chậm được tạo ở lớp yêu cầu trình duyệt. Các lượt suy luận thành công vẫn gọi máy chủ thật. Đã thử lại riêng mô hình lỗi và kiểm tra ảnh cũ không thay ảnh mới. [Nhật ký](../outputs/web_demo/inspection_20261213_v2/resilience.json) · [Trạng thái lỗi mô phỏng](../outputs/web_demo/inspection_20261213_v2/after/injected-failure.png)
- **Dữ liệu và kiểm thử tự động.** TestClient đã đối chiếu nhãn validation với bộ chấm và kiểm tra nguồn báo cáo ba và bốn mô hình. Chrome kiểm thử mô-đun thực nghiệm với hai bộ dữ liệu thật từ TestClient, khớp 2.736 lượt kiểm tra ô bảng, nhãn thanh, chênh lệch và ma trận với JSON gốc. Trường hợp thiếu số đo được mô phỏng riêng. Bản tích hợp đã mở cả sáu mục và kiểm tra phản hồi PNG, PDF. [Số liệu](../outputs/web_demo/inspection_20261213_v2/numeric-qa.log) · [43 kiểm thử Python đạt](../outputs/web_demo/inspection_20261213_v2/python-tests.log) · [Kiểm tra cú pháp JavaScript](../outputs/web_demo/inspection_20261213_v2/node-check.log)
- **Đánh giá thiết kế.** [Bộ kiểm tra của skill](../outputs/web_demo/inspection_20261213_v2/design-check.json) còn 18 phát hiện sau ba lượt, không dùng ngoại lệ. 14 phát hiện liên quan khuôn trang giới thiệu, khoảng lề, tiêu đề và hiệu ứng. Giao diện ưu tiên ảnh và thao tác kiểm tra theo [yêu cầu](PROMPT_WEB_SHELF_AI.md). Một phát hiện do ảnh P087 gốc 416 × 416 được phóng vừa khung, ảnh có thể mờ khi soi lớn. Hai cảnh báo chồng chữ thuộc các hàng ngoài vùng cuộn. Đã xác minh [dòng cuối](../outputs/web_demo/inspection_20261213_v2/after/mobile-list-end.png) nằm phía trên thanh rà ở cả 320, 390 và 1.440 px. Công cụ cũng báo tiêu điểm trên bộ chọn sắp xếp. Viền 2 px nằm trên phần tử bao biểu tượng và đã [kiểm tra bằng Tab](../outputs/web_demo/inspection_20261213_v2/after/sort-focus-390.png).
- Chưa xác minh camera hoặc cử chỉ trên điện thoại vật lý. Chưa đánh giá khả năng áp dụng tại cửa hàng bằng luồng này. Kiểm tra độ tương phản tự động không bao phủ mọi điểm ảnh nền hay mọi trạng thái. Bộ kiểm thử Python có cảnh báo tương thích tương lai của Starlette TestClient với httpx.

## Tệp liên quan

- Backend và kiểm thử gồm [web_demo.py](../src/psmart/web_demo.py), [web_evidence.py](../src/psmart/web_evidence.py) và [test_web_evidence.py](../tests/test_web_evidence.py).
- Giao diện gồm [index.html](../templates/web_demo/index.html), [app.js](../templates/web_demo/static/app.js), [app.css](../templates/web_demo/static/app.css), [sources.js](../templates/web_demo/static/sources.js), [viewer.js](../templates/web_demo/static/viewer.js), [viewer.css](../templates/web_demo/static/viewer.css), [compare.js](../templates/web_demo/static/compare.js), [experiments.js](../templates/web_demo/static/experiments.js), [experiments.css](../templates/web_demo/static/experiments.css), [icons.js](../templates/web_demo/static/icons.js) và [shelf.svg](../templates/web_demo/static/shelf.svg). Hai tệp Manrope WOFF2 lưu cục bộ cùng [giấy phép](../templates/web_demo/static/fonts/OFL.txt).
- [README](../README.md), [hướng dẫn mở dự án](../START_HERE.md) và [tiến độ](PROJECT_STATUS.md) đã cập nhật. Không huấn luyện lại, thay đổi checkpoint, nhãn hay ngưỡng. Bộ báo cáo ba mô hình trước đây vẫn ở [đây](../deliverables/baseline_report.pdf).

Để chạy lại kiểm thử Python và kiểm tra cú pháp từ gốc dự án, dùng PowerShell.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m unittest discover -s tests
Get-ChildItem .\templates\web_demo\static -Filter '*.js' | ForEach-Object { node --check $_.FullName }
```
