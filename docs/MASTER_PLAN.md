# Kế hoạch tổng thể — PS MART Shelf AI

Tài liệu này mô tả đích cần làm và điều kiện chuyển bước. Xem [trạng thái đã kiểm chứng](PROJECT_STATUS.md) để mở gói rà đang chờ duyệt và chọn [prompt triển khai](CODEX_PROMPTS.md) phù hợp.

## 1. Mục tiêu và phạm vi đã chốt

**Đề tài:** Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng.

**Đầu ra trước mắt** là web dùng được trên điện thoại để xem **vùng nào trên ảnh kệ cần kiểm tra**. SSDLite320–MobileNetV3 Large làm baseline, YOLO11n và YOLO11s là hai cấu hình đối chiếu. Chọn một mô hình cho demo sau khi có kết quả validation.

| Luồng | Người dùng cần cung cấp | Kết quả |
|---|---|---|
| **Demo phát hiện trên ảnh mới** | Ảnh kệ bán lẻ chưa biết trước. Có thể khoanh phần kệ muốn xem ngay trên ảnh. | Khung vùng nghi trống. Người dùng xác nhận từng khung hoặc đánh dấu báo nhầm. Kết quả cuối đếm vùng đã xác nhận cần kiểm tra. |
| **Kiểm tra kệ đã đăng ký** | Kệ có ảnh tham chiếu, sơ đồ trưng bày và phiên bản bố trí thật. | Đối chiếu box đã căn chỉnh với vị trí trên sơ đồ để nêu mặt hàng dự kiến. Luồng này dành cho giai đoạn có đủ dữ liệu kệ. |

Demo ảnh mới cần hiển thị rõ trường hợp có phát hiện, chưa phát hiện, ảnh không xử lý được hoặc mô hình chưa sẵn sàng. Lịch sử là phần bổ sung sau khi luồng tải ảnh và xác nhận chạy ổn. Kết quả thực nghiệm, báo cáo, hướng dẫn chạy và video demo thuộc đồ án.

### Phần để sau MVP

- Nhận dạng mọi SKU từ bao bì.
- Tự phát hiện mọi trường hợp đặt sai sản phẩm.
- Kiểm kê hàng phía sau hoặc trong kho; tính số lượng cần đặt hàng.
- Camera liên tục, multi-camera, mobile app native, kết nối KiotViet.
- Bắt buộc chạy đầy đủ Faster R-CNN và RT-DETR.

Không phát hiện gap không đủ để kết luận đủ hàng. Một sản phẩm khác lấp vị trí Pepsi có thể che mất tình trạng thiếu Pepsi. Kết quả phải phản ánh đúng giới hạn này.

## 2. Kiến trúc dự kiến

| Thành phần | Lựa chọn | Trách nhiệm |
|---|---|---|
| UI | HTML/CSS/JavaScript responsive, do FastAPI phục vụ | Tải/chụp ảnh, khoanh vùng xem nếu cần, xem và xác nhận từng khung |
| API | Python + FastAPI | Kiểm tra đầu vào, điều phối inference, trả JSON |
| Xử lý ảnh | OpenCV | Căn chỉnh, xử lý tọa độ, vẽ minh họa |
| Mô hình | Torchvision SSDLite320–MobileNetV3 Large và Ultralytics YOLO11n/s | Phát hiện `empty_space`. Chọn một cấu hình cho demo sau khi đánh giá. |
| Logic kệ khi có sơ đồ | Mã Python và planogram JSON/SQLite | Ánh xạ vùng trống vào vị trí trưng bày của kệ đã đăng ký |
| Lưu trữ nếu làm lịch sử | SQLite và file ảnh trong runtime | Lưu lần kiểm tra và xác nhận của nhân viên |
| Thực nghiệm | Script train/eval, CSV/JSON/biểu đồ | Kết quả có thể kiểm chứng |

Đây là lựa chọn khởi đầu nhằm giảm số công cụ phải cài. Không cần thêm Node/React chỉ để làm giao diện của MVP. Nếu có lý do thực tế để đổi công nghệ, ghi rõ quyết định và chi phí tiến độ.

### Luồng detector trên ảnh mới

1. Người dùng tải ảnh. API xác minh ảnh mở được và thống nhất hướng. Nếu người dùng khoanh một vùng quan tâm, vùng đó chỉ áp dụng cho ảnh hiện tại.
2. Detector chạy trên ảnh đã thống nhất hướng, chưa nắn phối cảnh. Quy đổi dự đoán về tọa độ pixel của ảnh đang hiển thị rồi lọc theo vùng đã chọn, nếu có.
3. Hiện khung nghi trống cùng số vùng phát hiện. Nếu kết quả hợp lệ và không có khung, báo **“Chưa phát hiện vùng trống”**. Nếu ảnh lỗi, trả thông báo rõ ràng để tải lại. Khi chưa có trọng số, báo **“Mô hình chưa sẵn sàng”**.
4. Cho xác nhận từng khung hoặc đánh dấu báo nhầm. Tách số phát hiện tự động khỏi số vùng người dùng đã xác nhận. Ví dụ, hai phát hiện gồm một báo nhầm và một vùng đã xác nhận thì tổng kết **“1 vị trí cần kiểm tra”**.

### Luồng kệ đã đăng ký khi có planogram

1. Người dùng chọn đúng shelf_id.
2. API xác nhận ảnh hợp lệ, shelf_id và planogram đang hoạt động.
3. UI hỗ trợ xác nhận bốn góc kệ; tính biến đổi từ ảnh chụp sang hệ tọa độ tham chiếu. Ảnh đã căn chỉnh dùng để hiển thị và lấy crop slot nếu thực hiện bộ phân loại HOG+SVM.
4. Detector nhận ảnh chụp đã thống nhất hướng, **chưa nắn phối cảnh**, qua tiền xử lý của từng mô hình. Train, evaluate và infer giữ cùng quy ước này. Mô hình trả box `empty_space` và điểm tin cậy trong tọa độ ảnh chụp.
5. Biến đổi **bốn góc mỗi box** thành đa giác trong hệ tọa độ tham chiếu rồi đối chiếu với các slot. Các ngưỡng dùng để lọc/gắn cảnh báo được chọn trên validation. Không dùng trực tiếp tọa độ ảnh chụp để tra slot của ảnh tham chiếu.
6. Danh sách trả về gồm slot_id, expected_sku, product_name, lý do cảnh báo, vùng bằng chứng và trạng thái xác nhận.
7. Lưu ảnh gốc, ảnh căn chỉnh nếu cần, kết quả, thời gian, model_id, dataset_version, planogram_version.

Nếu chưa có trọng số thật, API phải báo mô hình chưa sẵn sàng. Có thể dùng dữ liệu mô phỏng để phát triển giao diện nhưng phải gắn nhãn demo và không đưa vào số liệu đánh giá.

### Căn chỉnh khi đối chiếu với planogram

Chụp di động khác camera cố định. Một ROI trên ảnh cũ không áp dụng trực tiếp cho ảnh mới. Khi cần đối chiếu planogram, dùng ảnh tương đối chính diện, có đủ mặt kệ và bước chọn hoặc xác nhận bốn góc. Biến đổi phối cảnh là xấp xỉ cho mặt trước kệ, không khôi phục vùng bị che hoặc toàn bộ cấu trúc 3D. Thử tình huống góc sai, kệ ngoài ảnh và ảnh mờ.

Tài liệu phương pháp: [OpenCV geometric transformations](https://docs.opencv.org/4.x/da/d6e/tutorial_py_geometric_transformations.html).

## 3. Chính sách ổ D

Folder ví dụ: `D:\PSMart_CV`. Mọi tài nguyên do dự án quản lý đặt trong folder này, gồm môi trường, thư viện, caches, weights, dataset, outputs và database. Python nền/Windows/driver/ứng dụng VS Code hoặc Codex vẫn có thể có thành phần trên C; dự án không can thiệp di chuyển các thành phần hệ thống đó.

| Đường dẫn tương đối | Dùng cho |
|---|---|
| `.venv/` | Packages Python riêng của dự án |
| `.cache/pip/`, `.cache/torch/`, `.cache/huggingface/` | Cache các công cụ sử dụng |
| `.cache/tmp/`, `.config/` | File tạm và cấu hình dự án |
| `data/raw/public/policenta_v15/` | ZIP và export gốc của nguồn ban đầu |
| `data/raw/public/fyp_v4/` | ZIP và export gốc của nguồn ứng viên, lưu riêng |
| `data/raw/psmart/` | Ảnh gốc cửa hàng và thông tin buổi chụp khi có |
| `data/working/` | Ảnh/nhãn đang rà soát, chưa khóa |
| `data/processed/public_v0/` | Bản Policenta đã khóa cho lượt chạy thử kỹ thuật |
| `data/processed/policenta_reviewed_v1/` | Bản chỉ dùng Policenta đã chốt nhãn, kế thừa test của `public_v0` sau khi xác minh |
| `data/processed/policenta_approved/` | Bộ Policenta đã chốt nhãn cho huấn luyện đối chiếu. Mỗi lần bổ sung có một phiên bản khóa trong cùng thư mục. |
| `data/processed/public_v1/` | Bản public kết hợp nếu Policenta và FYP cùng đạt yêu cầu |
| `data/processed/mixed_v1/` | Bản kết hợp public và PS MART, chỉ khi dữ liệu local đủ điều kiện |
| `data/manifests/`, `data/provenance/` | Split, nhóm ảnh, nguồn và thay đổi nhãn |
| `configs/` | Cấu hình training, inference, planogram |
| `models/pretrained/` | Trọng số nguồn tải có chủ đích |
| `models/trained/` | Model được chọn, kèm metadata |
| `outputs/audits/`, `outputs/train/`, `outputs/eval/` | Báo cáo audit, run training, đánh giá |
| `runtime/uploads/`, `runtime/db/` | Ảnh người dùng và SQLite |
| `src/`, `scripts/`, `tests/` | Mã nguồn và kiểm tra cần thiết |
| `docs/`, `deliverables/` | Tài liệu, báo cáo, slide, demo |

Đọc WINDOWS_STORAGE trước khi cài. Chỉ chọn interpreter trong VS Code chưa đảm bảo các cache của library cùng ở D. Bootstrap phải chạy trong mọi tiến trình liên quan.

## 4. Thứ tự triển khai và điều kiện chuyển bước

Chạy từng prompt theo thứ tự. Trước và sau mỗi bước, tra hoặc cập nhật [PROJECT_STATUS.md](PROJECT_STATUS.md) với đường dẫn bằng chứng. Chỉ quay lại bước đã xong khi tệp nguồn, môi trường hoặc kết quả xác minh thay đổi.

| Bước | Việc cần làm | Dấu hiệu hoàn thành |
|---|---|---|
| A · [Prompt 1](CODEX_PROMPTS.md#prompt-1) | Xác minh môi trường trên D | Launcher dùng đúng `.venv` và cache/temp dự án. Có log kiểm tra. |
| B · [Prompt 2](CODEX_PROMPTS.md#prompt-2) | Audit kỹ thuật Policenta, FYP, đối chiếu ảnh trùng | Có hồ sơ nguồn, báo cáo, manifest nháp, overlay và danh sách cặp cần rà. |
| B · **[Prompt 3A](CODEX_PROMPTS.md#prompt-3a)** | Chuẩn bị rà nhãn và trùng ảnh | Có quy tắc box, hàng đợi và log quyết định. Mục chưa duyệt còn `pending`. |
| B · [Prompt 3B](CODEX_PROMPTS.md#prompt-3b) | Khóa bản Policenta cho so sánh chính | `policenta_void_g1_g5_v2` có 682 train, 197 validation, 112 test, cấu hình lớp, manifest và tệp khóa. Mỗi nhóm phát triển thuộc một split. |
| C · [Prompt 4](CODEX_PROMPTS.md#prompt-4) | Chạy thử sau khi có dataset đã khóa và được giao bước huấn luyện | Kiểm tra PyTorch/GPU, tải trọng số vào dự án và chạy mẫu nhỏ. Loss hữu hạn, có checkpoint và box đúng tọa độ ảnh. |
| D · [Prompt 5](CODEX_PROMPTS.md#prompt-5) | Chuẩn bị đánh giá PS MART, có thể làm song song | Ghi nhóm buổi chụp, nhãn và phạm vi kiểm tra. Nếu ít nhóm, giữ ảnh riêng. Chỉ xem xét `mixed_v1` khi đủ nhóm và nhãn cho các tập độc lập. |
| E · [Prompt 6A](CODEX_PROMPTS.md#prompt-6a) | Huấn luyện và so sánh B1, E1, E2 | Có ba run truy xuất được, cùng phiên bản đã khóa, split và bộ chấm. Chọn checkpoint/ngưỡng bằng validation trước khi mở test. |
| F · [Prompt 6B](CODEX_PROMPTS.md#prompt-6b) | Tích hợp và kiểm thử demo | Chạy được hoàn chỉnh trên ảnh mới và điện thoại. Tách rõ phát hiện tự động, kết quả được xác nhận và trạng thái lỗi. |
| F · [Prompt 7](CODEX_PROMPTS.md#prompt-7) | Báo cáo, slide, video và gói chạy thử | Có hướng dẫn tái lập, run nguồn của từng số liệu và demo chạy với trọng số đã có sẵn. |

`public_v0` là bản chạy thử. `policenta_reviewed_v1`, `policenta_approved` và `policenta_void_approved_v1` lưu các bản khóa trước. Lượt đối chiếu kế tiếp dùng `policenta_void_g1_g5_v2`, gồm 682 train, 197 validation và 112 test. 54 ảnh liên quan cảnh test dùng cho đối chiếu bổ sung. Bộ ghi riêng vùng bỏ qua và giữ `source_split` để truy lại nguồn. [Bản Policenta hiện tại](../data/processed/policenta_void_g1_g5_v2/dataset_card.md)

## 5. Lịch tham khảo và thời điểm hoàn thành

Lịch 10 ngày dùng để tham khảo khi phân bổ công việc. Ngày 1–2 dành cho môi trường và audit. Ngày 3–4 ưu tiên rà nhãn, khóa dữ liệu và chạy thử khi đủ điều kiện. Ngày 5–7 tập trung ba run chính và luồng demo. Ngày 8–10 đánh giá cuối, xem lỗi, viết báo cáo và diễn tập.

Chuyển bước ngay khi đạt điều kiện trong bảng ở mục 4. Có thể hoàn thành trong 1–2 ngày nếu đã khóa dataset hợp lệ, có kết quả đo thực tế cho ba mô hình, demo chạy hoàn chỉnh trên ảnh mới và các tài liệu bàn giao đã sẵn sàng. Ghi ngày hoàn thành theo kết quả kiểm chứng thực tế.

Lượt Policenta dùng cùng bản khóa `policenta_void_g1_g5_v2` cho cả ba mô hình qua pipeline năm lớp có xử lý vùng bỏ qua. Thử demo trên ảnh mới và chỉ dùng G1 để cảnh báo. Việc ghép thêm nguồn, lịch sử và luồng planogram có thể làm sau. Có thể dựng UI song song với quá trình chuẩn bị mô hình nếu gắn rõ dữ liệu minh họa và trạng thái mô hình chưa sẵn sàng. Chỉ chạy một tác vụ huấn luyện nặng tại một thời điểm trên GPU của dự án.

## 6. Ma trận thực nghiệm tối thiểu

| Mã | Cấu hình | Vai trò | Điều kiện |
|---|---|---|---|
| P0 | SSDLite320–MobileNetV3 Large và YOLO11n, `public_v0`, chạy nhỏ | Kiểm tra pipeline trên train và validation | Chưa kết luận chất lượng |
| B1 | SSDLite320–MobileNetV3 Large | Baseline detector thuộc họ SSD | Dùng cùng bản khóa `policenta_approved` đã chọn cho cả ba detector |
| E1 | YOLO11n, cùng phiên bản public và split với B1 | Đối chiếu baseline với bản YOLO11 nhỏ | Chung nhãn, quy trình chọn ngưỡng và bộ chấm với B1 |
| E2 | YOLO11s, cùng phiên bản public và split với B1/E1 | Đối chiếu baseline và kiểm tra khác biệt khi tăng quy mô YOLO11 | Cùng kích thước đầu vào và chính sách train với E1 |
| E0 (tùy chọn) | YOLO11n, đối chứng `policenta_reviewed_v1` và `public_v1` | Xem ảnh hưởng của việc thêm nguồn FYP | Cả hai bản đã khóa, cùng ảnh, nhãn và split của phần Policenta, cùng tập đánh giá độc lập |
| B0 (tùy dữ liệu) | HOG+SVM, ảnh crop slot PS MART | Baseline đặc trưng truyền thống | Có nhóm train/validation, nhãn đã duyệt và alignment dùng chung |

Ba detector khởi tạo từ trọng số detection có sẵn rồi tinh chỉnh cho lớp `empty_space`. Dùng chung bộ chấm trong tọa độ ảnh gốc. Báo mAP50, mAP50–95, Precision, Recall và thời gian xử lý trên cùng máy, batch 1 và cùng độ chính xác số. SSDLite có đầu vào 320 × 320. Hai bản YOLO dùng cùng `imgsz` đã chọn. So sánh SSDLite với YOLO theo toàn bộ cấu hình, vì độ phân giải và cách tiền xử lý cũng ảnh hưởng kết quả.

Mỗi crop cho HOG+SVM lưu `parent_image_id`, `group_id`, `slot_id` và `split`, kế thừa split của ảnh nguồn; không chia ngẫu nhiên lại sau khi crop. Scaler và mọi bước học từ dữ liệu chỉ fit trên train. Các tham số SVM chọn bằng validation.

Nếu làm E0, giữ kiến trúc, khởi tạo, seed và cấu hình nhất quán, ghi số bước và thời gian thực tế vì số ảnh khác nhau. Khóa tập đánh giá chung trước khi train. Kết quả kiểm tra PS MART không dùng để chọn mô hình hoặc ngưỡng nếu các ảnh đó đã được giữ riêng cho đánh giá cuối.

Các thí nghiệm ablation là phần tùy chọn của MVP. Ưu tiên đối chứng dữ liệu có thiết kế rõ và đủ bằng chứng đánh giá.

### Đánh giá ở ba cấp

1. **Detection:** Precision/Recall, mAP50, mAP50–95 của box; public và local báo riêng.
2. **Slot alert, nếu có planogram và nhãn slot:** Precision/Recall/F1 cho vị trí cần kiểm tra, tỷ lệ unknown và lỗi gắn sai sản phẩm dự kiến. Nếu triển khai HOG+SVM, dùng chung ground truth slot để so với các detector.
3. **Ứng dụng:** thời gian end-to-end mỗi ảnh và model-only latency trên cùng máy; upload/alignment/inference/postprocess; khả năng chạy trên điện thoại.

Ảnh kệ mới chọn ngẫu nhiên có thể dùng để demo và quan sát kết quả. Để tính mAP, Precision hoặc Recall, dùng tập ảnh đã gán nhãn, giữ riêng và chốt trước. Ba mô hình phải chạy trên đúng cùng danh sách ảnh. Nếu lấy mẫu ngẫu nhiên từ tập giữ riêng để so sánh, lưu danh sách và seed. Giữ ảnh cùng buổi hoặc gần trùng trong cùng nhóm khi chia dữ liệu. Ảnh demo đã dùng để chỉnh mô hình được tính là ảnh phát triển.

Không dùng diện tích bbox như diện tích thực trống hoặc tỷ lệ tồn kho. Nếu có slot bị che, báo coverage/unknown để tránh mô hình trông tốt chỉ vì bỏ qua tình huống khó.

Phân biệt nhãn thật `not_observable` với việc phần mềm tự trả unknown. Nhãn thật không đủ quan sát được báo riêng, không ép thành âm tính. Trên toàn bộ slot có nhãn thật rõ ràng, nếu một slot có gap nhưng hệ thống trả unknown, tính đó là chưa đưa được cảnh báo đúng trong Recall của hệ thống. Không loại các dự đoán unknown để làm đẹp F1. Nếu báo thêm điểm trên phần đã có quyết định, ghi rõ đó là điểm có điều kiện và kèm coverage.

### Những thông tin phải lưu cho mỗi run

- Mã run, thời gian, commit mã nguồn nếu có.
- Dataset version, manifest hash, class mapping.
- Nguồn checkpoint, phiên bản thư viện, Python, GPU/driver, torch CUDA build.
- Seed, resolution, batch, optimizer, LR, epochs/bước thực chạy, augmentation.
- Checkpoint chọn theo validation nào; metric/threshold selection.
- Metrics và đường dẫn predictions/report, không ghi đè run khác.

## 7. Trách nhiệm người dùng và Codex

| Người dùng | Codex |
|---|---|
| Chọn folder thật trên D | Đọc root, tạo cấu trúc và bootstrap đúng đường dẫn |
| Tải dataset khi trang yêu cầu tài khoản | Kiểm tra archive, tạo công cụ audit và báo cáo |
| Xác nhận định nghĩa khoảng trống, rà ảnh bất thường | Vẽ overlay, tổng hợp review queue, áp dụng quyết định có log |
| Chụp ảnh PS MART, cung cấp buổi chụp và kệ/sản phẩm dự kiến | Kiểm kê ảnh, xác định cách dùng theo nhóm khi đủ dữ liệu, tạo cấu hình planogram |
| Xác nhận nhãn đúng và kết quả demo | Huấn luyện, đánh giá, tích hợp, ghi nguồn bằng chứng |
| Hiểu phương pháp để thuyết trình | Giải thích code, mô hình, giới hạn và cách tái lập |

Codex có thể tự thực hiện những việc kỹ thuật đã được giao. Những thông tin thực tế chưa có, như vị trí thật dành cho SKU nào, phải đến từ người dùng; không tự suy đoán.

## 8. Rủi ro và cách ứng phó

| Rủi ro | Dấu hiệu | Hành động |
|---|---|---|
| Nhãn public không nhất quán | Lớp lạ, box cả tầng và box khe nhỏ lẫn nhau | Sửa/cách ly theo quy tắc, giảm số ảnh nếu cần |
| Ít ảnh PS MART hoặc ít nhóm độc lập | Kệ hoặc điều kiện chụp quá ít để chia tập | Giữ ảnh mới để kiểm tra riêng, ghi rõ số ca và phạm vi quan sát |
| Mô hình không tổng quát sang cửa hàng | Local validation bỏ sót/báo nhầm | Kiểm tra nhãn, bổ sung tình huống mới, thu hẹp loại kệ |
| Góc chụp làm sai tên hàng | Box đúng nhưng gán nhầm slot | Sửa alignment, hướng dẫn chụp, xác nhận góc; không chỉ đổi model |
| GPU hết bộ nhớ | OOM khi chạy thử | Giảm batch, kiểm tra resolution, chỉ một run nặng; ghi cấu hình |
| Cài nhầm packages/cache lên C | sys.executable/cache lệch root | Dừng cài thêm, sửa launcher; không xóa đồ của dự án khác |
| Quá tải tính năng | Chưa có demo nhưng đang thử model thứ 4 | Ưu tiên B1, E1, E2 và luồng demo cơ bản |
| Test bị dùng để tối ưu | Sửa liên tục theo ảnh lỗi test | Ghi nhận test đã dùng, cần held-out mới hoặc hạ mức kết luận |

## 9. Bộ sản phẩm nộp

- Source, README, requirements/lock và cài đặt đã kiểm chứng.
- Dataset card, quy tắc nhãn, provenance, manifests và split; chỉ phân phối ảnh theo quyền và điều kiện nguồn.
- Checkpoint được chọn với model metadata.
- Bảng kết quả detector và cảnh báo, latency, ảnh thành công/thất bại.
- Phần mềm, dữ liệu cấu hình kệ có thể tái tạo, video demo.
- Báo cáo, slide, giới hạn và hướng phát triển SKU recognition.

Không đặt ngưỡng điểm đẹp trước khi baseline chạy. Trước final test, chốt tiêu chí theo validation và mục tiêu cảnh báo, rồi báo đầy đủ kết quả đạt/chưa đạt.

## 10. Tiếp tục workspace hiện tại

Đọc [trạng thái và bằng chứng](PROJECT_STATUS.md) để biết bản `public_v0` đã khóa và kết quả kiểm tra pipeline của Prompt 4. Xem [hướng dẫn dữ liệu](DATASET_GUIDE.md) để xử lý nhãn rỗng, lệch nghĩa và nhóm trùng khi chuẩn bị các phiên bản sau.

## Nguồn kỹ thuật

- [Policenta dataset](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)
- [FYP v4 — nguồn ứng viên](https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4)
- [Ultralytics dataset format](https://docs.ultralytics.com/datasets/detect/)
- [Ultralytics YOLO11](https://docs.ultralytics.com/models/yolo11/)
- [Torchvision SSDLite320–MobileNetV3 Large](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
- [PyTorch installation selector](https://pytorch.org/get-started/locally/)
- [OpenCV perspective transforms](https://docs.opencv.org/4.x/da/d6e/tutorial_py_geometric_transformations.html)
- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [Browser camera secure context](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)

Các lựa chọn phạm vi, lịch và tiêu chí chuyển bước trong tài liệu là đề xuất cho dự án này. Số ảnh PS MART sẽ được xác nhận theo dữ liệu thực tế.
