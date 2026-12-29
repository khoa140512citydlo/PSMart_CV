# Prompt triển khai Policenta V3 · Ba lớp, bốn mô hình, một bộ dữ liệu

Khi người dùng giao thực hiện prompt này, hãy trực tiếp triển khai trong workspace PS MART Shelf AI từ rà nhãn đến kiểm thử web. Nếu người dùng chỉ yêu cầu đọc, đánh giá hoặc chỉnh prompt, giữ nguyên dữ liệu, code và các lượt huấn luyện.

Mục tiêu của đồ án là phát hiện khoảng trống trên kệ, phân biệt ba loại khoảng trống và so sánh bốn detector trong cùng điều kiện đánh giá. Dùng tiếng Việt có dấu. Phân biệt việc đã làm, số đo thật, giả thuyết và phần chưa xác minh.

**Quyết định đã chốt** là dùng riêng Policenta v15, ba lớp G1–G3 và duy nhất một phiên bản dữ liệu mới cho bảng so sánh chính. Tên đích là `policenta_void_3class_v3`. Giữ nguyên phiên bản năm lớp `policenta_void_g1_g5_v2`, toàn bộ ảnh nguồn, nhãn cũ, checkpoint, báo cáo, lịch sử thực nghiệm và đường chạy web V2. Không trộn FYP, Retail, PS MART hoặc dữ liệu ngoài vào V3. Không thêm mô hình thứ năm.

## 1. Kiểm tra trước khi sửa

Đọc [AGENTS.md](../AGENTS.md), [hướng dẫn lưu trữ](WINDOWS_STORAGE.md), [kế hoạch](MASTER_PLAN.md), [các prompt cũ](CODEX_PROMPTS.md), [tiến độ](PROJECT_STATUS.md), [quy tắc dữ liệu](DATASET_GUIDE.md), [lịch sử rà nhãn](POLICENTA_RECHECK.md), [sổ thực nghiệm](EXPERIMENTS.md) và [web hiện tại](WEB_DEMO.md). Dùng các mốc cũ làm hồ sơ lịch sử. Áp dụng quyết định V3 ở trên cho lượt này khi tài liệu cũ còn ghi ba mô hình, năm lớp hoặc tìm thêm khung.

- Xác minh thư mục gốc thực tế trên ổ D. Dùng `scripts/project-python.ps1`, `.venv` riêng, bootstrap trước khi nạp thư viện nặng, cache và thư mục tạm trong dự án. Kiểm tra Python, CUDA, GPU, VRAM, dung lượng trống và trọng số pretrained sẵn có. Giữ tệp mới trong workspace. Không tải ảnh ra ngoài hay thay đổi môi trường hệ thống.
- Đọc [hồ sơ V2](../data/processed/policenta_void_g1_g5_v2/dataset_card.md), [khóa](../data/processed/policenta_void_g1_g5_v2/lock.json), [manifest](../data/processed/policenta_void_g1_g5_v2/manifest.csv), [sổ từng Void](../data/processed/policenta_void_g1_g5_v2/nhan_theo_void.csv), `ignore_regions.json`, `data_spec.yaml`, ảnh và nhãn nguồn. Kiểm tra mã băm trước khi kế thừa. Ghi bản kiểm kê đầu vào và kết quả test phần mềm trước khi sửa.
- Đọc [chẩn đoán V2](../outputs/audits/policenta_g1_g5_diagnosis_20261213/report.md). Các ca cần giải quyết gồm G5 từng được dùng cho hai tình huống ngược nhau ở P254 và P020, G4 thường bị nhận thành G3, 265/266 G2 train có cạnh ngắn dưới 32 px khi quy về 640 px. Đó là bằng chứng để thiết kế kiểm tra. Không dùng nhãn dự đoán để quyết định nhãn thật. Không giả định đổi số lớp sẽ cải thiện mô hình.

Lưu tiến độ theo bước, mã ảnh và dòng Void, có thể tiếp tục sau gián đoạn. Tạo đường dẫn riêng cho từng lần thử. Chỉ tái sử dụng kết quả nếu xác minh được đúng cấu hình và hash. Nếu tên đích đã tồn tại, xác minh và tái sử dụng bản khóa tương ứng hoặc tạo phiên bản kế tiếp có ghi nhận, tuyệt đối không ghi đè.

## 2. Khóa quy tắc phân loại trước khi rà hàng loạt

**Chỉ phân loại các Void gốc.** Mỗi dòng nguồn có đúng một quyết định. Không vẽ thêm, dịch biên, nới, thu, tách hay gộp Void. Không dùng lệnh `+1` trong quy trình cũ. Giữ nguyên đa giác trong hồ sơ, xuất bbox bằng khung bao của chính đa giác khi detector yêu cầu.

| ID công khai và YOLO | Mã và tên | Dấu hiệu bắt buộc | Trường hợp dễ nhầm |
|---|---|---|---|
| 0 | G1 Trống thật | Mặt đỡ, ray, vách, ô chia hoặc nhịp bày lặp lại cho thấy một vị trí bày hàng đang bỏ trống | Khe hẹp vẫn là G1 nếu đủ bằng chứng. Một mảng tối hay chiều rộng khung riêng lẻ chưa đủ. |
| 1 | G2 Hở giữa | Khoảng cách ngang tự nhiên giữa sản phẩm còn hiện diện, phù hợp nhịp bày, không thấy một vị trí bày bị thiếu | Kiểm tra hai bên và các sản phẩm tương tự cùng tầng trước khi loại trừ G1. |
| 2 | G3 Hở trên | Khoảng chừa chiều cao tự nhiên phía trên sản phẩm còn bày, có căn cứ từ tầng kệ hoặc các chồng tương tự | Nếu nghi thiếu một lớp sản phẩm nhưng không xác định được ô bỏ trống, giữ vùng chưa rõ. |

Xét G1 trước. Sau đó mới xét G2 và G3 dựa trên cảnh xung quanh. Khi không có căn cứ chọn duy nhất một lớp, ghi `ignore` và lý do. Không có G4, G5, G6 hoặc lớp “khác” trong đầu ra V3. Chỉ G1 tạo đề nghị kiểm tra kệ.

- Rà lại cả G1–G3 cũ lẫn G4, G5, vùng từng chuyển từ G6, vùng từng bị loại hoặc bỏ qua. Không chuyển hàng loạt theo mã cũ. Vị trí còn hàng lùi sâu nhưng phía trước lộ mặt kệ không tự động là G1. Vùng quá sâu, bị che, chói hoặc mơ hồ giữ `ignore` khi thiếu căn cứ. Nếu Void nguồn rõ ràng đánh dấu sai đối tượng, ghi `excluded_wrong` kèm lý do, không xóa dòng gốc. Phân biệt vùng đã xác nhận là nền với vùng chưa rõ.
- Tạo trước một bộ ví dụ từ train gồm ca rõ, ca ranh giới, khe hẹp, ví dụ P254 và đối chứng P020 từ validation. Xem đúng Void trong ảnh toàn cảnh và ảnh cắt có lề, ẩn nhãn cũ và dự đoán ở lượt đầu. Chụp lại ví dụ, giải thích vì sao chọn lớp hoặc bỏ qua. Cố định phiên bản quy tắc trước khi rà test.
- Tự rà trực quan theo lô và ghi từng quyết định có căn cứ. Không dùng mã lớp cũ, kích thước khung hoặc suy luận tự động thay lượt xem ảnh. Rà lần hai trên mẫu phân tầng train và validation, gồm các lớp hiếm và các ca bất đồng. Ghi mẫu số, tỷ lệ đồng ý, bảng chuyển lớp và các ca phải sửa. Nếu cùng người hoặc cùng tác nhân rà hai lần, ghi đúng là kiểm tra lặp. Không giả mạo xác nhận của con người. Nếu đổi quy tắc, rà lại mọi dòng bị ảnh hưởng trước khi khóa.
- Dùng cùng quy tắc đã cố định cho test và tập đối chiếu riêng, ẩn dự đoán và điểm cũ. Cách ly kết quả rà test khỏi lựa chọn mô hình, augmentation và ngưỡng. Không điều chỉnh định nghĩa lớp để khớp điểm test.

## 3. Bảo toàn ảnh và kiểm tra chất lượng

Đối chiếu các mốc đầu vào sau với tệp thật. Cột cuối là số ảnh có nhãn trong V2, chỉ để phát hiện chênh lệch khi chuyển đổi.

| Tập | Ảnh | Void nguồn | Ảnh V2 có ít nhất một nhãn |
|---|---:|---:|---:|
| train | 682 | 4.637 | 646 |
| val | 197 | 1.294 | 186 |
| test | 112 | 754 | 111 |
| test_related | 54 | 372 | 54 |
| Tổng | 1.045 | 7.057 | 997 |

- Giữ nguyên `image_id`, mã tra cứu, ảnh, `source_split`, split dự án và nhóm cảnh V2. Có 991 ảnh trong ba tập chính. 54 ảnh `test_related` chỉ đối chiếu bổ sung, không tham gia học, chọn mô hình, đo thời gian hoặc tính điểm chính. Không chia ngẫu nhiên lại, kể cả khi cắt ảnh. Đây là split tùy chỉnh. Test cũ đã từng được chấm với V2, ghi rõ giới hạn này.
- Đọc đủ ảnh và nhãn, kiểm tra kích thước, hướng EXIF, file hỏng, hash, lớp, tọa độ hữu hạn, diện tích dương, biên, bbox lặp, dòng thiếu và trùng ảnh. Kiểm tra trùng byte, gần trùng và nhóm cảnh trong và giữa các tập. Kiểm tra trực quan các cặp nghi vấn. Bảo vệ toàn bộ nhóm test lịch sử. Khi phát hiện rò rỉ thật, cô lập ca liên quan, báo rõ ảnh hưởng và giải quyết trước khi khóa. Không âm thầm đổi split để đủ số ảnh.
- Viết bộ tạo V3 riêng hoặc mở rộng có kiểm tra phiên bản. `src/psmart/build_policenta_void_g1_g5.py` hiện giữ nguyên G1–G5 cũ và chỉ xét quyết định mới cho G6. V3 phải cho phép quyết định mới trên từng dòng nguồn. Lưu khóa `(image_id, source_line)`, nguồn và chuỗi dòng gốc, hình học gốc, lớp cũ, căn cứ cũ, lớp mới hoặc trạng thái, lý do, người/tác nhân rà, thời điểm, phiên bản quy tắc và lịch sử sửa.
- Phân biệt bốn tình huống ở cấp ảnh. Ảnh có lớp hợp lệ được học và chấm trên phần đủ căn cứ. Ảnh có vùng bỏ qua giữ đúng mặt nạ. Ảnh âm toàn ảnh cần bằng chứng người rà xác nhận không có mục tiêu của cả ba lớp. Ảnh rỗng chưa xác nhận phải bỏ qua toàn ảnh. Ảnh có G2/G3 và không có G1 vẫn có đối tượng. Xác nhận âm G1 trước đây chưa đủ xác nhận âm cả ba lớp.
- Chỉ dùng `excluded_wrong` cho khung được xác định chắc chắn là nền, không phải một trong ba lớp. Nếu khung bị trùng hoặc chồng mục tiêu thật, ghi lỗi riêng và bảo toàn mục tiêu hợp lệ. Ảnh còn vùng `ignore` không đủ điều kiện làm âm toàn ảnh. Nếu thiếu xác nhận âm, giữ `ignore_full_image` cho ảnh rỗng, đưa vào danh sách riêng và tiếp tục các phần đủ căn cứ. Không coi mọi vùng ngoài Void nguồn đã được rà đầy đủ. Nêu giới hạn này khi diễn giải báo nhầm.

**Điều kiện khóa V3.** Đối soát đủ 1.045 ảnh và 7.057 dòng. Tổng số G1 + G2 + G3 + ignore + excluded_wrong phải khớp số Void nguồn cho từng ảnh và từng tập. Không còn dòng chưa xử lý, không có khung mới, không có nhóm bị rò rỉ. Một trạng thái ignore có lý do là quyết định hợp lệ. Không đặt chỉ tiêu số khung mới theo lớp. Xác nhận từng lớp có mẫu trong train và đo được trên validation trước khi chọn cấu hình. Nếu thiếu mẫu, báo hạn chế, không tự sinh nhãn.

Xuất gói tại `data/processed/policenta_void_3class_v3/` gồm ảnh hoặc tham chiếu ảnh bất biến, nhãn, manifest, sổ Void, quyết định, `data_spec.yaml`, `ignore_regions.json`, danh sách âm đã xác nhận, `dataset_card.md`, trang HTML tra ảnh và `lock.json`. Khóa hash ảnh, nhãn, sổ quyết định, quy tắc, danh sách split, lớp và vùng bỏ qua. Báo theo split số ảnh lưu, ảnh học/chấm thực, số nhóm cảnh, số khung từng lớp, kích thước khung, tỷ lệ G1 hẹp, số ảnh âm, ảnh bỏ qua và lý do. Cung cấp bảng đối chiếu trước/sau và ảnh minh họa từng lớp.

## 4. Nâng cấp code và kiểm thử trước khi train chính thức

Đọc trực tiếp mã trong `src/psmart/`, `templates/web_demo/` và `tests/`. Kiểm tra các điểm sau bằng test hồi quy cho cả V2 và V3.

| Khu vực | Việc cần làm |
|---|---|
| `policenta_detector_data.py`, `run_detector_comparison.py` | Đăng ký cấu hình theo phiên bản. Kiểm tra tên, số lớp, thứ tự, split, hash và phạm vi nhãn. Bỏ đường trả sớm làm mất ignore đối với V3. Đọc trạng thái âm và bỏ qua từ manifest. Từ chối phiên bản lạ. Hỗ trợ preflight, smoke, pilot, train, test, latency cho cả nhóm ba detector và nhóm YOLO26n. |
| `train_yolo.py`, `train_yolo_partial.py` | Thay số lớp cố định bằng cấu hình đã xác minh. Ba lớp mang ID 0–2. Bảo toàn loss có mặt nạ cho YOLO11 và cả hai nhánh one-to-many, one-to-one của YOLO26n. Kiểm tra validator và hậu xử lý thật của từng kiến trúc. |
| `train_ssdlite.py`, `ssdlite_ignored.py` | SSDLite có nền nội bộ ID 0 và ba lớp ID 1–3. Đổi ngược về 0–2 trước khi chấm. Kiểm tra chọn mẫu nền khó, ảnh âm thật và vùng bỏ qua. |
| `detection_metrics.py` | Dùng cùng bộ chấm trong hệ pixel ảnh gốc đã thống nhất hướng. Kiểm tra tọa độ sau resize, letterbox và ánh xạ ngược. G1 giữ ID 0. Kiểm tra đầu ra từng lớp, ma trận 3 × 3 và trường hợp không đủ mẫu. |
| `plot_baseline_comparison.py`, `web_demo.py`, `web_evidence.py`, JavaScript và CSS | Tách đường dẫn, thông tin run, thứ tự lớp, bảng, ma trận và bộ lọc theo phiên bản. Loại bỏ giả định năm lớp ở nhánh V3, kể cả các cột dự đoán cố định trong `experiments.js`. |

Ràng buộc bắt buộc cho cả bốn detector và bộ chấm:

1. Không tính loss nền trong vùng bỏ qua. Nhãn hợp lệ được ưu tiên khi chồng vùng ignore. Batch hoàn toàn bị bỏ qua không được cập nhật trọng số. Ảnh âm đã xác nhận phải tạo tín hiệu nền và dự đoán sai trên ảnh đó phải được tính.
2. Khi chấm theo quy tắc dự án, bỏ dự đoán nếu ít nhất 50% diện tích dự đoán nằm trong một vùng ignore và không khớp vị trí với khung đã biết tại IoU 0,50. Kiểm tra riêng lỗi nhầm lớp và dự đoán trùng gần khung thật. Ảnh bỏ qua toàn ảnh không đóng góp TP, FP, FN hoặc mẫu số. Ghi số ảnh, vùng và dự đoán bị bỏ qua.
3. Thử ảnh ngang, dọc, ảnh có EXIF, khung sát biên, đa giác, khung nhỏ, cặp chồng lớp, ảnh không có dự đoán, ảnh âm và ảnh có cả nhãn hợp lệ lẫn ignore. Thử cố ý sai mã băm, sai lớp, sai split và trộn checkpoint V2 với V3 trong fixture tạm. Hệ thống phải từ chối dữ liệu không tương thích.
4. Kiểm tra CLI thực tế bằng `--help`. Hiện CLI chưa nhận V3, mặc định có thể trỏ tới bộ cũ. Luôn chỉ định dataset. Bổ sung cách chạy riêng YOLO11n để thử nghiệm có đối chứng. Lưu lệnh PowerShell chạy được với đường dẫn run thật, có sẵn cách tiếp tục sau gián đoạn. Không đưa lệnh chưa hỗ trợ vào hướng dẫn như lệnh đã chạy.
5. Chạy bộ test Python của dự án và kiểm tra cú pháp JavaScript. Xác minh khóa trước mỗi lượt. Chạy smoke một epoch trên cùng 12 ảnh train và 12 ảnh validation cho cả bốn detector, phủ đủ lớp và trường hợp ignore nếu có. Sau đó chạy pilot một epoch trên train và validation đầy đủ. Kiểm tra loss hữu hạn, bước tối ưu thực, checkpoint nạp lại được, danh sách dự đoán và overlay đúng hướng. Tách các lượt kỹ thuật khỏi bảng chính. Không mở kết quả test trong giai đoạn này.

## 5. Đo riêng tác dụng của từng cải tiến trên tập phát triển

Trước hết đo phân bố V3 sau rà, không suy ra trọng số lớp từ thống kê V2. Dùng YOLO11n 640, seed 42, cùng khởi tạo, bộ chấm, lịch học và dữ liệu V3. Dựa trên pilot, chốt ngân sách epoch, số mẫu mỗi epoch, batch và tiêu chí lựa chọn trước lượt A. Dùng cùng ngân sách cố định, tắt dừng sớm riêng cho A–D, ghi số bước thực và mọi batch bị bỏ qua. So B với A để đo lấy mẫu, C với A để đo biến đổi ảnh, D với B và C để đo hiệu quả kết hợp. Các lượt thăm dò này độc lập với bốn lượt chính ở mục 6.

| Mã | Thay đổi cần đo | Câu hỏi |
|---|---|---|
| A | Lấy mẫu thông thường, không augmentation ngẫu nhiên | Mốc V3 của YOLO11n là bao nhiêu? |
| B | A + lấy mẫu cân bằng có giới hạn | G2 và G1 hẹp có cải thiện mà ít tăng báo nhầm G1? |
| C | A + augmentation nhẹ | Khả năng nhận diện trên validation có cải thiện? |
| D | A + hai thay đổi của B và C | Hiệu quả kết hợp so với từng thay đổi riêng ra sao? |

Ghi tỷ lệ mất cân bằng và điểm A–D thực tế. Áp dụng cách chọn checkpoint và ngưỡng ở mục 6 cho từng lượt. Nếu chỉ tiêu chính tăng nhưng Recall G1 hoặc Recall G1 hẹp giảm, phải nêu riêng đánh đổi, tránh kết luận chung rằng khả năng cảnh báo tốt hơn.

- **Cân bằng lớp.** Chỉ tính trọng số từ train, xét một ảnh có thể chứa nhiều lớp. Giới hạn số lần lặp theo ảnh và nhóm cảnh. Ghi phân bố trước và sau lấy mẫu, số ảnh độc nhất và số bước. Giữ nguyên số mẫu mỗi epoch khi so sánh. Nếu thử trọng số loss, tách thành lượt riêng. Không nhân bản validation hoặc test.
- **Augmentation.** Chỉ biến đổi sau khi chia tập và trong train. Đề xuất ban đầu gồm độ sáng ±15%, tương phản nhẹ, xoay ±3°, tỉ lệ 0,9–1,1, dịch tối đa 5%, lật ngang xác suất 0,5. Tắt lật dọc, mosaic, mixup và cắt mạnh. Không bật cờ rồi mặc định rằng ảnh đã đổi. Đường train YOLO có nhãn một phần hiện chặn augmentation nhẹ và đặt `augment=False`. Thực hiện đồng bộ ảnh, khung thật và vùng ignore cho cả YOLO và SSDLite. Kiểm tra overlay, clipping, biến đổi nghịch, seed và trường hợp cắt mất mục tiêu. Nếu phép biến đổi làm mất nhãn hoặc tạo nền sai, bỏ phép biến đổi đó và ghi rõ.
- **Khung nhỏ.** Theo dõi G1 hẹp, G2 và các nhóm kích thước. Thử riêng 640 so với 960 khi tài nguyên cho phép, train và suy luận cùng kích thước. Có thể thử chia ảnh thành ô chồng lấn trong một nhánh bổ sung nếu kết quả vẫn yếu. Giữ ô cắt cùng split và nhóm của ảnh mẹ, xử lý khung cắt biên và ignore, quy về tọa độ ảnh gốc, kiểm soát trùng do ghép ô, đo thời gian cả ảnh. Không gộp các Void nguồn. Không đưa hai nhánh này vào bảng chính 640. Ghi ảnh nguồn 416 × 416 và giới hạn chi tiết.
- **Chọn cấu hình.** So mAP50–95 validation, F1, Recall G1 hẹp, Recall G2 và FP G1. Dùng mAP50–95 làm tiêu chí chính, khi bằng nhau ưu tiên Recall G1 hẹp cao, tiếp đó FP G1 thấp và cấu hình đơn giản. Nếu có đánh đổi, báo số tuyệt đối và lý do. Giữ A nếu các thay đổi không giúp theo tiêu chí đã khóa. Không bắt buộc mọi thử nghiệm phải tăng điểm. Chỉ áp dụng chính sách chung đã kiểm chứng cho bảng bốn mô hình. Ghi rõ lựa chọn này được thăm dò trên YOLO11n. Không dùng test để quyết định.

## 6. Thực nghiệm chính thức trên một mốc V3

| Vai trò | Detector | Kích thước chính |
|---|---|---|
| B1, baseline | Torchvision SSDLite320–MobileNetV3 Large | 320 × 320 |
| E1 | YOLO11n | 640 × 640 |
| E2 | YOLO11s | 640 × 640 |
| E3 | YOLO26n | 640 × 640 |

- Fine-tune cả bốn từ trọng số detection pretrained tương ứng, ghi nguồn và SHA-256. Dùng đúng một khóa V3, cùng ảnh, nhãn, nhóm, quy tắc ignore, cách lấy mẫu, chính sách augmentation, bộ chấm và ngân sách chính. Khác biệt tiền xử lý, độ phân giải, loss và hậu xử lý đặc thù phải được công bố. Đây là so sánh các cấu hình detector hoàn chỉnh.
- Mặc định đề xuất batch 4, tối đa 80 epoch, patience 15, seed 42. Kiểm chứng bằng pilot, chốt ngân sách trước lượt chính. Nếu thiếu VRAM, chọn batch chung khả thi và ghi thay đổi. Ưu tiên đủ bộ bốn với seed 42, sau đó lặp đủ bộ với 43 và 44 nếu tài nguyên cho phép. Khóa danh sách seed trước khi chấm test. Chạy tuần tự một tác vụ nặng trên GPU. Không chọn seed tốt nhất. Báo từng seed và trung bình ± độ lệch chuẩn khi đủ các lượt tương ứng. Nếu chỉ chạy một seed, ghi rõ.
- Chọn checkpoint tốt nhất theo mAP50–95 validation của bộ chấm chung. Chọn riêng ngưỡng từng mô hình và seed bằng cực đại micro-F1 ở IoU 0,50 trên validation, hòa điểm lấy ngưỡng cao hơn. Lưu checkpoint, ngưỡng, dự đoán validation, cấu hình và mã băm. Chọn mô hình web từ validation theo tiêu chí đã công bố, dùng seed 42 cho bản trình diễn.
- Chỉ chạy đánh giá test sau khi khóa trọn bộ mô hình, cấu hình, seed, ngưỡng và mã chấm. Mỗi cặp mô hình × seed được chấm một lần trên đúng danh sách 112 ảnh test, báo số ảnh thực chấm. Không dùng test để sửa nhãn theo dự đoán, chọn lại checkpoint, điều chỉnh ngưỡng hoặc chuyển mô hình mặc định. Không trộn điểm pilot hay điểm V2 vào bảng V3.
- Lưu riêng mỗi run dưới `outputs/train/` với thời điểm và mã duy nhất. Ghi phiên bản thư viện, phần cứng, seed, optimizer, lịch học, batch, độ chính xác số, biến đổi thực tế, số epoch và bước, epoch tốt nhất, lý do dừng, thời gian, hash dữ liệu, checkpoint và dự đoán từng ảnh. Kiểm tra hash trước và sau train.

## 7. Chấm điểm, phân tích sai số và đo tốc độ

Tách rõ ba câu hỏi sau trong báo cáo và giao diện.

1. **Tìm đúng vị trí hay chưa?** Ghép một-một theo vị trí, chưa xét lớp, tại IoU ≥ 0,50. Ghi TP, FP, FN, Precision, Recall, F1 và số cặp ghép.
2. **Với những vị trí ghép được, phân loại đúng bao nhiêu?** Xuất ma trận 3 × 3 với hàng là nhãn thật, cột là dự đoán. Báo số cặp đúng lớp trên tổng cặp đã ghép, riêng từng lớp và toàn bộ. Ghi rõ đây là kết quả có điều kiện, không bao gồm vùng chưa ghép. Phân tích riêng G1 ↔ G2, G1 ↔ G3 và G2 ↔ G3.
3. **Hệ thống phát hiện đúng cả vị trí lẫn lớp tới đâu?** Chấm lại theo từng lớp bằng bộ chấm chung. Báo mAP50, mAP50–95, AP, Precision, Recall, F1, TP/FP/FN và số khung chuẩn từng lớp. Tính AP từ danh sách điểm xếp hạng theo quy tắc dự án, không cắt trước bằng ngưỡng vận hành. Không suy ra TP đúng lớp bằng đường chéo ma trận ghép theo vị trí. Không diễn giải mAP thành phần trăm ảnh đúng.

Báo riêng Recall G1, số báo nhầm, bỏ sót và Recall G1 hẹp kèm tử số/mẫu số. Khe hẹp có cạnh ngắn dưới 32 px khi quy cạnh dài ảnh về 640 px cho mọi mô hình. Báo số ảnh âm đã xác nhận bị báo nhầm nếu có. Nêu cách tính trung bình, số mẫu, số vùng bỏ qua và giới hạn nhãn một phần. Thiếu mẫu hoặc số đo ghi rõ lý do, không điền 0 thay thế.

- Phân tích lỗi trên validation bằng ví dụ ảnh có cả dự đoán và nhãn chuẩn. Tách lỗi điểm thấp, sai biên, nhầm lớp, dự đoán trùng và bỏ sót. Đối chiếu chênh lệch train/validation trên ảnh gốc, tắt augmentation khi đo. Báo kết quả bất lợi và độ biến động giữa seed.
- Đo riêng suy luận và thời gian từ đọc tệp đến trả khung. Dùng cùng máy, GPU, FP32, batch 1, cùng 40 ảnh validation cố định theo seed 42, thứ tự, số lần làm nóng và số lần lặp giống nhau. Đồng bộ GPU trước và sau khi đo. Báo median, p90 theo ms/ảnh, số tham số và FLOPs nếu đo được, kèm đầu vào, công cụ và quy ước. Thời gian một lượt web hiển thị riêng.
- Bảng chính lấy SSDLite320 làm mốc. Hiển thị chênh lệch tỷ lệ theo điểm phần trăm, lỗi theo số khung, thời gian theo ms. Bổ sung biểu đồ học, PR/F1 theo ngưỡng validation, ma trận và đối chứng A–D. Không tuyên bố V3 tốt hơn chỉ vì mAP ba lớp cao hơn mAP năm lớp. Nếu cần so lịch sử, chấm riêng G1 ở cùng định nghĩa, ảnh, nhãn, ignore và quy tắc trên validation, ghi giới hạn. Không kết luận hiệu quả tại cửa hàng từ Policenta.

## 8. Website, tài liệu và bàn giao

Duy trì các chức năng đã nghiệm thu theo [prompt web](PROMPT_WEB_SHELF_AI.md), thay thông tin lớp theo đúng phiên bản. Không dùng các ví dụ số khung V2 làm kết quả kỳ vọng của V3.

- Xuất kết quả mới, bảng, PNG, PDF và metadata truy xuất nguồn vào thư mục V3 riêng trong `deliverables/`. Giữ bộ báo cáo năm lớp và cấu hình trỏ model cũ. Với V3, xác minh hash checkpoint ở cả kết quả chất lượng và tốc độ, cùng nhãn, thứ tự ID, ngưỡng, tập ảnh và điều kiện đo. Từ chối trộn V2/V3, khác seed ngoài giao thức hoặc sai phiên bản. Thiếu bằng chứng phải hiện đúng trạng thái, không giả lập phát hiện hay số liệu.
- Giữ ba mục **Kiểm tra kệ**, **Đối chiếu ảnh**, **Kết quả thực nghiệm**. V3 chỉ có G1, G2, G3. Chỉ G1 cho phép đánh dấu tạm cần kiểm tra, báo nhầm và hoàn tác. Thư viện giữ 197 ảnh validation. Nhãn tham chiếu, khung bỏ qua và ảnh không chấm lấy đúng V3. Kiểm tra chuyển mô hình, số khung, chọn vùng chồng, đồng bộ zoom, ảnh cắt cùng vị trí, A/B, lưới bốn mô hình và sáu chủ đề biểu đồ. Không suy ra số lượng tồn kho hoặc kệ đầy khi chưa phát hiện G1.
- Chạy kiểm thử tích hợp API, đối chiếu bảng và biểu đồ với JSON gốc. Mở Chrome thật ở độ rộng 1.440, 1.024, 768, 390, 320 px. Thử P087, P041, ảnh tải lên, ca ignore, mô hình thiếu và phản hồi đến muộn. Tìm ca chồng khung thực tế của V3 hoặc kiểm thử riêng bằng fixture được ghi rõ. Lưu ảnh chụp, log, đường dẫn web và tình trạng thử trên điện thoại thật. Chỉ chuyển mặc định sang V3 khi đủ mô hình, số liệu và kiểm thử, có cách quay lại V2.
- Cập nhật README, START_HERE, tài liệu dữ liệu, thực nghiệm, tiến độ và web. Lưu các mốc lịch sử. Bàn giao lệnh PowerShell đã kiểm chứng từ kiểm kê đến chạy web, bảng số liệu gốc, link tới bản khóa và từng run, so sánh bốn mô hình, lý do chọn mô hình demo, hạn chế, lỗi còn tồn tại và kịch bản trình diễn khoảng 60 giây.

## 9. Trình tự chạy và điều kiện hoàn thành

Khi nhận yêu cầu thực hiện prompt này, hãy làm trực tiếp theo thứ tự trên, chạy kiểm thử, xử lý lỗi và tiếp tục trong phạm vi được giao. Nếu chỉ được giao một phần, dừng ở ranh giới phần đó. Khi gặp lỗi thật, ghi chính xác bước bị chặn, lưu tiến độ, tiếp tục phần độc lập và chỉ ra cách chạy tiếp. Không xác nhận hoàn thành thay cho phần chưa chạy.

- [ ] **Dữ liệu** — Kiểm kê và quyết định đủ từng Void, bảo toàn hình học và nhóm, kiểm tra chéo, có khóa V3 cùng thống kê số ảnh thực dùng.
- [ ] **Mã nguồn** — Test hồi quy V2/V3 đạt, xác minh không trộn phiên bản, smoke và pilot chạy được trên cả bốn mô hình.
- [ ] **Huấn luyện** — Đã đối chứng A–D trên validation, khóa cấu hình chung, đủ bốn checkpoint chính thức cho mỗi seed công bố.
- [ ] **Đánh giá** — Khóa lựa chọn trước test, đủ điểm từng lớp, định vị, phân loại, G1 hẹp, lỗi và tốc độ, mọi số có nguồn.
- [ ] **Trình diễn** — Web V3 lấy dữ liệu thật, có bằng chứng kiểm thử và đường chạy lại. Hồ sơ V2 nguyên vẹn.
