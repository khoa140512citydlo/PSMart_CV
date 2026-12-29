# Bàn giao dự án PSMart_CV từ ChatGPT sang Codex

> Tài liệu bàn giao lịch sử. Khi tiếp tục, dùng [tiến độ đã kiểm chứng](PROJECT_STATUS.md), [kế hoạch hiện hành](MASTER_PLAN.md) và [các prompt triển khai](CODEX_PROMPTS.md). Các đề xuất mô hình, trạng thái dữ liệu và thứ tự cũ bên dưới được giữ để đối chiếu.

Cập nhật: 04/12/2026 (Asia/Saigon).

Tệp này tổng hợp các quyết định và tiến độ được trao đổi trong ChatGPT. Đây không phải báo cáo kiểm tra trực tiếp máy Windows. Codex trong VS Code cần đối chiếu workspace thực tế, tiếp tục phần đã có và ghi bằng chứng cho phần hoàn thành.

## 1. Mục tiêu và phạm vi

**Đề tài:** Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng.

Đây là dự án cuối kỳ môn Thị giác máy tính. Người dùng muốn đề tài có tính thực tế, sử dụng AI, có baseline, so sánh mô hình, phần mềm demo và báo cáo. Kế hoạch ban đầu là một MVP trong 10 ngày; cần đối chiếu tiến độ hiện tại, không tự suy ra ngày nộp từ ngày của tệp này.

Phần mềm phục vụ nhân viên PS MART:

1. Chọn một kệ đã đăng ký.
2. Chụp hoặc tải ảnh kệ.
3. Xác nhận vùng kệ và căn chỉnh để đối chiếu vị trí.
4. Phát hiện vùng trống bằng mô hình thị giác máy tính.
5. Đối chiếu vị trí trống với sơ đồ trưng bày (planogram).
6. Hiển thị ảnh đánh dấu và mặt hàng dự kiến cần kiểm tra/bổ sung.
7. Cho nhân viên xác nhận và lưu lịch sử.

**Cách diễn đạt kết quả:** “Vị trí dành cho sản phẩm X có dấu hiệu trống, cần kiểm tra/bổ sung.”

Tên X đến từ planogram được đăng ký, không phải detector tự nhận dạng mọi SKU từ bao bì. Detector khoảng trống không đủ để xác nhận hết hàng trong kho, số lượng phải đặt thêm, hoặc sản phẩm X bị thiếu khi một sản phẩm khác đang lấp vị trí của X. Không phát hiện khoảng trống cũng không chứng minh kệ đầy.

Phạm vi khởi đầu: 1–2 kệ đã đăng ký; có thể thu hẹp xuống một kệ nếu dữ liệu địa phương hạn chế.

## 2. Trạng thái mới nhất và mức độ xác nhận

| Hạng mục | Thông tin hiện có | Việc Codex phải kiểm tra |
|---|---|---|
| Workspace | Người dùng và ảnh chụp trước đây cho biết dự án là D:\PSMart_CV, đang mở trong VS Code | Lấy root thực tế, chỉ thao tác trong PSMart_CV trên ổ D |
| Tài liệu | Bộ tài liệu kế hoạch đã được đặt trong dự án | Đọc bản đang có; giữ các thay đổi triển khai mới hơn |
| Python/GPU | Báo cáo Codex trước đây: Python 3.11.9, RTX 4060 Laptop 8 GB | Kiểm tra lại trước khi cài thư viện huấn luyện |
| Python nền | Đường dẫn từng được báo: D:\Android\DevData\Python\Python311\python.exe | Xác minh tồn tại và phiên bản; không lấy venv lab khác |
| Quyền ghi | Trước đây từng có Access is denied; người dùng được hướng dẫn cấp Modify riêng cho folder dự án | Chưa có bằng chứng trong cuộc chat rằng vấn đề đã được xử lý xong; kiểm tra trong chính phiên Codex thường |
| Policenta | Nguồn được chọn là empty-shelf-detection phiên bản 15 | ZIP/export có tồn tại không, đã audit/chuẩn hóa đến đâu |
| FYP | Người dùng xác nhận đã tải supermarket-empty-shelf-detector phiên bản 4 | Vị trí ZIP, export và nội dung thực tế |
| PS MART | Người dùng cho biết có 49 ảnh trong D:\PSMART_PIC, rồi xác nhận đã thêm theo hướng dẫn | Kiểm tra thư mục đích và số ảnh thực nhận |
| Môi trường | Có yêu cầu tạo .venv, cache, temp trên D | Không mặc định đã tạo hoặc đã cài xong |
| Nhãn/huấn luyện | Chưa có bằng chứng trong cuộc chat về nhãn PS MART đã duyệt, training hoàn tất hay metrics | Đối chiếu file/log thật nếu workspace đã tiến xa hơn |

**Thư mục ảnh PS MART được hướng dẫn:**
`D:\PSMart_CV\data\raw\psmart\batch_001`

Ảnh cần nằm trực tiếp trong batch_001. Nếu bị lồng thêm PSMART_PIC, báo cấu trúc thực tế trước khi đề xuất sắp xếp.

batch_001 là **đợt nhập ảnh**, chưa nói lên số buổi chụp, số kệ hoặc nhóm cảnh độc lập. Đây cũng không phải batch size khi training.

Thư mục gốc D:\PSMART_PIC được hướng dẫn giữ làm bản gốc; chưa xóa hay di chuyển bản gốc này.

## 3. Tài liệu phải đọc và các thay đổi so với kế hoạch cũ

Đọc các tệp đang có trong workspace:

- START_HERE.md
- AGENTS.md
- README.md
- docs/MASTER_PLAN.md
- docs/WINDOWS_STORAGE.md
- docs/DATASET_GUIDE.md
- docs/CODEX_PROMPTS.md

Tham khảo các mẫu trong templates nếu còn dùng: image_manifest.csv, slot_review.csv, source_record.example.json, planogram.example.json.

Các cập nhật mới từ người dùng cần được phản ánh vào kế hoạch:

1. Ảnh PS MART hiện có theo người dùng là **49 ảnh**, thay cho giả định dự kiến thu thập 100–200 ảnh.
2. Bổ sung **FYP v4** để xem xét kết hợp với Policenta v15 sau audit.
3. Không bắt buộc tạo mixed_v1 nếu dữ liệu PS MART không đủ nhóm độc lập cho cả thích nghi, validation và kiểm thử.
4. Công việc hiện tại tập trung môi trường và dữ liệu; chưa có yêu cầu bắt đầu tải trọng số/huấn luyện.
5. Người dùng vừa xác nhận đã thêm ảnh; chưa có báo cáo kiểm tra bộ 49 ảnh trong cuộc trò chuyện.

Cập nhật có chọn lọc các tài liệu bị ảnh hưởng và ghi rõ lý do. Không ghi đè toàn bộ kế hoạch, sửa AGENTS.md để vượt quyền, hay dựng lại dự án đang có. Nếu thấy thay đổi mới hơn trong workspace, đối chiếu chúng với yêu cầu hiện tại và tiếp tục từ trạng thái thực tế.

Tài liệu môn học chưa được cung cấp đầy đủ trong bản bàn giao này. Nếu cần xác nhận mức độ bám sát chương trình hoặc rubric, đọc tài liệu thật mà người dùng cung cấp; không tự khẳng định đã đọc đủ.

## 4. Môi trường và chính sách lưu trữ trên D

Người dùng yêu cầu mọi tài nguyên do dự án quản lý nằm trong folder dự án trên D:

| Thành phần | Đường dẫn tương đối dưới project root |
|---|---|
| Môi trường Python riêng | .venv/ |
| Cache | .cache/pip/, .cache/torch/, .cache/huggingface/ |
| File tạm và cấu hình | .cache/tmp/, .config/ |
| Dữ liệu gốc | data/raw/ |
| Bản làm việc để sửa/gán nhãn | data/working/ |
| Dataset đã chuẩn hóa, có phiên bản | data/processed/ |
| Danh mục ảnh và nguồn | data/manifests/, data/provenance/ |
| Cấu hình mô hình và sơ đồ kệ | configs/ |
| Trọng số nguồn và model đã chọn | models/pretrained/, models/trained/ |
| Báo cáo kiểm tra | outputs/audits/ |
| Kết quả huấn luyện/đánh giá | outputs/train/, outputs/eval/ |
| Ảnh ứng dụng và cơ sở dữ liệu | runtime/uploads/, runtime/db/ |

Dùng launcher/bootstrap của dự án để đặt cache/temp trước khi chạy từng tiến trình. Chỉ chọn interpreter trong VS Code chưa chứng minh pip cache/temp đã đúng chỗ. Dùng Python của .venv để cài/chạy công cụ, không thay môi trường lab khác hoặc biến môi trường hệ thống một cách không cần thiết.

Việc tài nguyên dự án ở D không có nghĩa Windows, driver, VS Code hay dữ liệu hệ thống Codex hoàn toàn không sử dụng C.

Nếu quyền ghi có lỗi, ghi lại lệnh, tài khoản và lỗi thật. Kiểm tra quyền bằng cách tạo, đọc rồi xóa một file kiểm tra duy nhất do chính lần kiểm tra tạo ra. Không tự cấp quyền toàn ổ D, reset ACL, đổi chủ sở hữu hàng loạt hoặc chạy mọi việc bằng quyền quản trị để che vấn đề.

Trước mắt ưu tiên thư viện phục vụ audit ảnh/dữ liệu. Chưa tải trọng số hoặc cài cả hệ huấn luyện chỉ để kiểm tra 49 ảnh.

## 5. Ba nguồn dữ liệu cần quản lý

### 5.1. Policenta v15

Nguồn:
https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15

Đường dẫn dự kiến:

- ZIP gốc: D:\PSMart_CV\data\raw\public\policenta_v15
- Export giải nén: D:\PSMart_CV\data\raw\public\policenta_v15\export

Đã hướng dẫn tải định dạng object detection YOLO TXT + YAML. Đọc YAML/nhãn thực nhận để xác định lớp và class ID.

Trong trao đổi trước có ghi nhận lớp Empty-space và một lớp tên bất thường là dấu nháy đơn. Đây là lý do phải audit; không mặc định ZIP thực nhận giống hoàn toàn mô tả và không tự chuyển mọi class ID thành 0.

### 5.2. FYP v4 — Supermarket Empty Shelf Detector

Nguồn:
https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4

Đường dẫn được hướng dẫn:

- ZIP gốc: D:\PSMart_CV\data\raw\public\fyp_v4
- Export giải nén: D:\PSMart_CV\data\raw\public\fyp_v4\export

Chọn phiên bản **4**. Không dùng thông tin split/preprocessing của phiên bản 1 để mô tả dữ liệu này. Người dùng đã tải, nhưng vị trí và nội dung ZIP phải được xác minh.

Lớp từng được ghi nhận trong trao đổi là 100- O-O-S. Chỉ ánh xạ sang empty_space sau khi xem box và xác nhận tương thích với quy tắc nhãn chung.

### 5.3. PS MART batch_001

Đường dẫn:
D:\PSMart_CV\data\raw\psmart\batch_001

Số ảnh người dùng báo: **49**, chưa phải số ảnh hợp lệ được audit.

Không coi ảnh chưa có nhãn là ảnh âm tính. Không tự suy ra tên sản phẩm, mã kệ, phiên chụp hoặc tình trạng kệ từ tên file. EXIF thời gian chỉ là một nguồn hỗ trợ; cần người dùng xác nhận khi chưa đủ bằng chứng.

### Nguyên tắc chung

- Giữ riêng nguồn, bản ZIP và raw; lưu URL/version, checksum archive, giấy phép thực nhận và lịch sử xử lý.
- Mọi thay đổi nhãn nằm trong bản working/processed có log.
- Kiểm tra cả trùng nội bộ nguồn và trùng giữa Policenta/FYP/PS MART.
- Perceptual hash chỉ đưa ra ứng viên gần trùng, không tự chứng minh hai ảnh là cùng một trạng thái hàng.
- Giữ tên file gốc trong manifest; tạo ID có nguồn để tránh va chạm tên khi ghép.
- SKU-110K không phải nguồn trực tiếp được chốt cho detection empty_space; không tự ghép nhãn sản phẩm của nó vào lớp khoảng trống.
- Không đòi tải thêm bộ thứ ba trước khi kiểm tra hai nguồn public hiện có.

## 6. Công việc Codex cần thực hiện ngay

Thực hiện trong phạm vi môi trường và dữ liệu; tận dụng công cụ đã có trước khi viết mới.

### A. Khảo sát workspace và kiểm tra môi trường

1. Xác nhận root PSMart_CV trên D và đọc tài liệu.
2. Liệt kê công cụ/dataset/report hiện có, tránh làm lại bước đã hoàn thành có bằng chứng.
3. Kiểm tra quyền ghi, interpreter và bootstrap.
4. Nếu cần chuẩn bị phần môi trường còn thiếu, chỉ sửa trong dự án theo docs/WINDOWS_STORAGE.md.
5. Xác minh đường dẫn Python, site-packages, pip cache và tempfile.gettempdir() trong chính tiến trình dùng cho dự án.

### B. Kiểm tra nguồn public hiện có

1. Tìm ZIP/export tại các thư mục nguồn đã định. Nếu chưa có, báo vị trí cần đặt, không tự đoán file ở một lab khác.
2. Giải nén an toàn vào thư mục nguồn tương ứng nếu cần, giữ ZIP gốc và tránh ghi đè nội dung khác.
3. Kiểm tra YAML, class ID, cặp ảnh/nhãn, định dạng box, tọa độ, ảnh lỗi, nhãn mồ côi, thiếu nhãn và các trường hợp bất thường.
4. Tạo overlay đại diện và danh sách toàn bộ trường hợp cần người dùng rà soát.
5. Chưa tự đồng nhất các lớp chưa hiểu hoặc quyết định ảnh thiếu nhãn là âm tính.
6. Kiểm tra trùng và gần trùng giữa các split và giữa hai nguồn.

### C. Kiểm tra 49 ảnh PS MART

1. Đếm ảnh thật; thống kê định dạng, kích thước, khả năng đọc và hướng EXIF.
2. Kiểm tra ảnh trùng hoàn toàn bằng hash và tạo nhóm ứng viên gần trùng.
3. Tạo contact sheet có tên file để người dùng xác định kệ/buổi chụp.
4. Bổ sung manifest theo mẫu hiện có; giữ các bản ghi của nguồn khác.
5. Ghi source=psmart và import_batch=batch_001. shelf_id/session_id/group_id chưa xác nhận thì để trống hoặc ghi rõ trạng thái cần xác nhận.
6. Ghi trạng thái nhãn thực tế. Nhãn chưa được rà soát không được tính là ground truth.
7. Báo ảnh cần xem lại, không tự xóa/đổi tên/resize/ghi đè ảnh raw.

### D. Cập nhật tiến độ và bước kế tiếp

1. Lưu báo cáo vào outputs/audits, manifest vào data/manifests, provenance vào data/provenance theo quy ước dự án.
2. Cập nhật MASTER_PLAN, DATASET_GUIDE và prompt kế tiếp ở những đoạn bị ảnh hưởng bởi FYP v4 và 49 ảnh.
3. Tạo docs/PROJECT_STATUS.md nếu chưa có; nếu đã có thì cập nhật, không tạo nhiều nguồn tiến độ mâu thuẫn.
4. Ghi việc đã kiểm chứng, đường dẫn bằng chứng, việc đang chờ rà nhãn và câu hỏi cần người dùng trả lời.
5. Đề xuất quy trình gán nhãn và phương án chia tập theo số nhóm thực tế. Chưa khóa split local khi chưa biết quan hệ giữa các ảnh.

Không yêu cầu người dùng xác nhận lại những kiểm tra/chuẩn bị thông thường đã được giao. Chỉ hỏi thông tin thực sự thiếu hoặc vấn đề quyền truy cập chặn công việc, kèm lý do cụ thể.

## 7. Quy tắc dữ liệu và chia tập

Nhiệm vụ detection ban đầu dùng một lớp đích: empty_space. Khoanh vùng trống liên tục thuộc vị trí trưng bày có thể quan sát; không khoanh lối đi, khoảng ngoài kệ, thanh kệ hay vật thể che. Cần thống nhất bằng ví dụ cho hàng lùi phía sau, khoảng hở bình thường và các trường hợp khó.

Ảnh không có vùng trống chỉ là âm tính sau khi rà soát. Không xóa box chưa hiểu rồi coi vùng đó là nền. Trường hợp chưa giải quyết được cần được cách ly khỏi phiên bản train để xử lý.

Các phiên bản được đề xuất:

| Phiên bản | Nội dung | Điều kiện |
|---|---|---|
| public_v0 | Policenta đã làm sạch | Giữ nếu đã tạo; không ghi đè |
| public_v1 | Policenta + FYP đã audit, thống nhất nhãn, xử lý trùng | Định nghĩa split/manifest mới rõ ràng |
| mixed_v1 | public_v1 + phần PS MART dành cho train | Chỉ tạo nếu giữ được nhóm độc lập cho validation/test cần thiết |

Không chia ngẫu nhiên 49 ảnh theo tỷ lệ chỉ để có đủ ba tập. Nhóm ảnh chụp liên tiếp, cùng đoạn video, gần trùng hoặc cùng tình huống phải được xét cùng nhau. Một batch nhập ảnh không tự tương đương một session. Crop và augmentation kế thừa split của ảnh gốc; augmentation chỉ áp dụng sau khi chia và trên train.

Nếu thiếu nhóm độc lập, có thể giữ phần PS MART làm đánh giá thăm dò và tập trung huấn luyện từ public. Cần ghi rõ số nhóm/tình huống và giới hạn kiểm chứng, không coi nhiều ảnh gần giống là nhiều mẫu độc lập. Chỉ dùng một phần local để thích nghi khi vẫn có cách đánh giá hợp lệ.

Cùng kệ xuất hiện ở các buổi độc lập có thể phù hợp cho ứng dụng trên kệ đã đăng ký. Kết quả đó chưa chứng minh khả năng ở kệ hoặc cửa hàng hoàn toàn mới.

Bảo vệ tập test đã khóa khi thêm nguồn. Những ảnh public gần trùng ảnh test không được lọt vào train/validation. Nếu phải sửa tập đã khóa, tạo phiên bản mới và ghi rõ thay đổi. Không dùng test để chọn threshold, checkpoint hay thiết kế mô hình.

## 8. Mô hình và cách so sánh dự kiến

Hướng ưu tiên của phương án ban đầu. Dùng [kế hoạch tổng thể](MASTER_PLAN.md) để xem lịch tham khảo và ma trận thực nghiệm hiện hành.

| Thí nghiệm | Cấu hình | Mục đích |
|---|---|---|
| A | YOLO11n fine-tune trên Policenta sạch | Baseline học sâu và mốc đối chiếu nguồn dữ liệu |
| B | YOLO11n fine-tune trên public_v1 | Đánh giá việc bổ sung FYP |
| C | YOLO11s fine-tune trên public_v1 | So sánh quy mô mô hình với B |
| D, nếu đủ dữ liệu | Thích nghi bằng local_train hoặc train mixed_v1 | Đánh giá ảnh hưởng dữ liệu PS MART |
| Baseline truyền thống, nếu đủ nhãn | HOG + SVM trên crop vị trí kệ đã căn chỉnh | So sánh quyết định có khoảng trống ở cấp slot |

Đây là cấu hình đề xuất cần đối chiếu tài nguyên và tiến độ, không phải kết quả đã chạy. YOLO11n và YOLO11s là hai quy mô cùng một họ mô hình. Không mô tả chúng là hai kiến trúc hoàn toàn độc lập.

Giữ cùng tập đánh giá đã khóa và chính sách validation cho những so sánh tương ứng. B và C dùng cùng phiên bản dữ liệu. Khi so A và B, giữ các thiết lập còn lại nhất quán trong khả năng cho phép và báo ngân sách bước/epoch/thời gian vì số ảnh khác nhau.

Nếu dùng HOG+SVM, cần nhãn slot được người dùng rà soát, đủ hai trạng thái và các nhóm độc lập. Crop kế thừa split ảnh nguồn; scaler và bước học đặc trưng chỉ fit trên train. Không ép baseline này chạy bằng nhãn giả hoặc nhãn lấy từ chính YOLO.

YOLOv8s là mở rộng khi phần cốt lõi đã ổn. Chưa ưu tiên triển khai đồng thời nhiều họ nặng như Faster R-CNN, DETR, RT-DETR.

## 9. Kiến trúc phần mềm và hình học cần giữ nhất quán

Stack dự kiến: Python, PyTorch, Ultralytics, OpenCV, FastAPI, HTML/CSS/JavaScript responsive, SQLite.

- YOLO train/evaluate/infer trên ảnh đã thống nhất hướng, **chưa nắn phối cảnh**, với preprocessing nhất quán.
- Planogram định nghĩa các slot và SKU/tên sản phẩm dự kiến trong một mặt kệ tham chiếu.
- Ảnh điện thoại thay đổi góc chụp; MVP hỗ trợ người dùng chọn/xác nhận bốn góc kệ.
- Tính homography từ ảnh chụp sang mặt tham chiếu.
- Biến đổi **cả bốn góc box** thành polygon trong mặt tham chiếu để ánh xạ vào slot. Không dùng box của ảnh chụp trực tiếp với tọa độ ảnh tham chiếu.
- Ảnh đã căn chỉnh dùng cho hiển thị và crop slot của baseline.
- Không diễn giải diện tích bounding box thành phần trăm thiếu hàng hay diện tích pixel trống chính xác.
- Planogram cần phiên bản. Không tự tạo tên sản phẩm hoặc suy SKU từ ảnh trống.
- Trường hợp không đủ quan sát/căn chỉnh kém phải có trạng thái rõ ràng.
- Nếu chưa có model thật, ứng dụng báo chưa sẵn sàng; dữ liệu minh họa UI phải được ghi là minh họa.

Bản đầu dùng chọn/tải ảnh từ điện thoại. Các tính năng camera trực tiếp, kho hàng, KiotViet, nhận dạng SKU và nhiều camera không phải phần bắt buộc của MVP.

## 10. Đánh giá và bằng chứng cần có ở giai đoạn sau

- Detection: Precision, Recall, mAP50, mAP50–95.
- Cảnh báo theo vị trí: Precision, Recall, F1, TP/FP/FN, lỗi gắn sai tên sản phẩm dự kiến.
- Báo public_test và psmart_test riêng; kèm số ảnh, số nhóm, số vùng/slot thực tế.
- Báo coverage/unknown. Phân biệt ground truth không đủ quan sát với trường hợp hệ thống tự trả unknown.
- Trên slot có ground truth quan sát rõ và thật sự có gap, trả unknown vẫn là chưa đưa được cảnh báo đúng trong recall toàn hệ thống.
- Thời gian inference và thời gian toàn luồng đo riêng trên cùng phần cứng.
- Mỗi run lưu model/config/dataset version/manifest hash/seed/phiên bản thư viện/checkpoint/threshold và đường dẫn bằng chứng.
- Chỉ báo số đo thực tế; không lấy điểm trên trang dataset làm kết quả của dự án.

## 11. Thông tin còn thiếu cần hỏi sau khi khảo sát

1. 49 ảnh được chụp trong một buổi hay nhiều buổi/ngày?
2. Có bao nhiêu kệ, ảnh nào thuộc kệ nào và các ảnh nào cùng một tình huống?
3. Đã có ảnh tham chiếu và danh sách vị trí–sản phẩm dự kiến cho kệ demo chưa?
4. Nhãn PS MART hoặc nhãn public đã được người dùng rà soát đến đâu?

Có thể làm audit kỹ thuật và contact sheet trước khi có câu trả lời. Gom câu hỏi dựa trên kết quả audit, không chặn việc kiểm tra file vì chưa có planogram.

## 12. Báo cáo kết thúc lượt làm việc đầu tiên

Báo bằng tiếng Việt, gồm:

- Root workspace thực tế và quyền ghi đã kiểm tra.
- Python executable, site-packages, pip cache, temp thực tế.
- Ba nguồn dữ liệu đang ở đâu, số ảnh/nhãn thực nhận, trạng thái audit.
- Các file vừa tạo hoặc cập nhật và đường dẫn tuyệt đối.
- Các lỗi còn lại, ảnh/nhãn cần người dùng rà soát.
- Contact sheet và manifest PS MART.
- Những việc chưa làm và bước kế tiếp cụ thể.
- Xác nhận phạm vi lượt này: chuẩn bị môi trường/dữ liệu; không chạy train hoặc tải trọng số mới.

Duy trì docs/PROJECT_STATUS.md để các phiên Codex sau tiếp tục từ bằng chứng thay vì phải kể lại toàn bộ cuộc trò chuyện.

## Nguồn và tài liệu để đối chiếu khi triển khai

- Quyết định dự án và trạng thái người dùng: cuộc trò chuyện ChatGPT được tổng hợp trong tệp này.
- Kế hoạch đang có trong workspace: START_HERE.md, AGENTS.md, README.md và docs/.
- Policenta v15: https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15
- FYP v4: https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4
- Ultralytics YOLO11: https://docs.ultralytics.com/models/yolo11/
- Định dạng detection: https://docs.ultralytics.com/datasets/detect/
- OpenCV geometric transformations: https://docs.opencv.org/4.x/da/d6e/tutorial_py_geometric_transformations.html
- Codex trong IDE: https://learn.chatgpt.com/docs/codex/ide

Các phiên bản package, cấu hình GPU và nội dung archive phải được xác minh tại lúc thực hiện. Các thư mục và thí nghiệm phía trên là quyết định tổ chức của dự án, không phải kết quả đã được kiểm chứng.

