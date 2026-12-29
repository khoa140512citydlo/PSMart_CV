# Prompt triển khai PS MART Shelf AI

**Lượt nâng cấp ba lớp** dùng [Prompt Policenta V3](PROMPT_POLICENTA_V3.md) cho toàn bộ quy trình từ rà Void đến so sánh bốn detector và cập nhật web. Đây là yêu cầu triển khai, chưa phải kết quả đã đo. Các prompt 3A, 3B, 6A và 6B dưới đây lưu quy trình các phiên bản trước.

Mỗi lượt dùng một prompt phù hợp với trạng thái trong [PROJECT_STATUS.md](PROJECT_STATUS.md). Phạm vi và tiêu chí chung ở [MASTER_PLAN.md](MASTER_PLAN.md). Luôn đọc [AGENTS.md](../AGENTS.md) và [DATASET_GUIDE.md](DATASET_GUIDE.md) trước khi chạm vào dữ liệu. Chạy từ workspace thực tế trên D bằng launcher trong [WINDOWS_STORAGE.md](WINDOWS_STORAGE.md).

| Bước | Việc chính | Điều kiện chuyển bước |
|---|---|---|
| [1](#prompt-1) | Kiểm tra môi trường | Launcher và công cụ dataset chạy đúng trong dự án |
| [2](#prompt-2) | Audit dữ liệu nguồn | Có báo cáo kỹ thuật, checksum và overlay |
| **[3A](#prompt-3a)** | **Chuẩn bị rà nhãn và nhóm trùng** | Có hàng đợi, quy tắc khoanh và log để người dùng duyệt |
| [3B](#prompt-3b) | Khóa phiên bản dataset | Ảnh được giữ đã duyệt, split không chung nhóm |
| [4](#prompt-4) | Chạy thử đường huấn luyện | Đọc nhãn, loss, checkpoint và suy luận đều đã kiểm chứng |
| [5](#prompt-5) | Chuẩn bị kiểm thử PS MART | Xác nhận nhãn và nhóm độc lập nếu có ảnh phù hợp |
| [6A](#prompt-6a) | So ba mô hình | Một tập test đã khóa, bảng điểm và bằng chứng từng run |
| [6B](#prompt-6b) | Tích hợp demo tải ảnh | Tải ảnh mới, xem vùng nghi trống, xác nhận hoặc báo nhầm |
| [7](#prompt-7) | Hoàn thiện bài nộp | Tài liệu chạy lại, kết quả thật và demo |

Bước 1, audit kỹ thuật và gói 3A đã có bằng chứng. Dùng Prompt 3B cho các quyết định đã duyệt đủ điều kiện đóng gói. Có thể chuẩn bị PS MART song song khi có người rà. Kết thúc mỗi lượt, ghi việc đã chạy, đường dẫn bằng chứng và việc còn chờ vào [PROJECT_STATUS.md](PROJECT_STATUS.md). Nếu tệp nguồn và bằng chứng còn khớp, dùng kết quả cũ. Giữ nguyên raw và các phiên bản đã khóa.

<a id="prompt-1"></a>
## Prompt 1 — Kiểm tra môi trường

```text
Kiểm tra môi trường PS MART Shelf AI trên máy Windows này. Đọc AGENTS.md,
docs/WINDOWS_STORAGE.md và docs/PROJECT_STATUS.md. Dùng workspace thực tế trên
ổ D, .venv của dự án và scripts/project-python.ps1. Ưu tiên kiểm tra môi trường
đang có, chỉ bổ sung phần thực sự còn thiếu.

Xác minh quyền ghi bằng một tệp thử duy nhất rồi xóa đúng tệp đó. Kiểm tra từ
tiến trình mới: Python executable, site-packages, pip cache, tempfile và các
đường dẫn cache/config. Chạy module src.psmart.check_environment và pip check
qua launcher. Nếu cài công cụ dataset, dùng Python của .venv với -m pip. Ghi
phiên bản thực tế và lệnh đã chạy. Không đổi driver, biến môi trường toàn máy,
quyền ổ D hoặc môi trường lab khác. Không tải trọng số hay train.

Hoàn thành khi công cụ dataset chạy ổn, tài nguyên dự án nằm đúng dưới root,
và đã ghi bằng chứng môi trường trong outputs/environment và PROJECT_STATUS.
```

<a id="prompt-2"></a>
## Prompt 2 — Audit kỹ thuật nguồn

```text
Đọc AGENTS.md, docs/DATASET_GUIDE.md và báo cáo audit trong PROJECT_STATUS.
Đối chiếu ZIP/export của Policenta v15 và FYP v4 theo từng nguồn. Nếu tệp
khớp bằng chứng, dùng báo cáo đã có. Nếu nguồn mới hoặc thay đổi, audit vào
run mới. Lưu URL, phiên bản, giấy phép, SHA-256 và đếm thực tế theo split.

Kiểm tra ảnh đọc được, cặp ảnh/nhãn, kích thước, ID lớp, cú pháp và tọa độ box,
nhãn thiếu/rỗng/mồ côi. Tạo overlay và hàng đợi những trường hợp cần xem.
Đối chiếu trùng byte và gần trùng trong nguồn, chéo nguồn, trong và giữa các
split, kể cả ảnh PS MART nếu có. Báo số ảnh thực nhận và số nhóm riêng.
Dùng pHash để tìm ứng viên, giữ kết luận ngữ nghĩa và quyết định nhóm cho 3A.

Đầu ra: báo cáo/run riêng trong outputs/audits, manifest nháp và hồ sơ nguồn.
Giữ nguyên raw. Chưa map lớp, khóa dataset, tải trọng số hay train.
```

<a id="prompt-3a"></a>
## Prompt 3A — Chuẩn bị vòng rà nhãn và ảnh trùng

Dùng prompt này khi cần chuẩn bị một lượt rà mới. Gói đang có được liên kết ở [PROJECT_STATUS.md](PROJECT_STATUS.md). Audit kỹ thuật chỉ cho biết tệp đọc được và box có hợp lệ về cấu trúc. Người rà cần xác nhận ý nghĩa của vùng khoanh và các vùng mục tiêu bị bỏ sót.

```text
Hãy thực hiện Prompt 3A. Đọc AGENTS.md, docs/DATASET_GUIDE.md và theo link
trong docs/PROJECT_STATUS.md tới các báo cáo, overlay và nhóm ảnh trùng đã có.
Tạo một thư mục mới dưới data/working/label_review/<review_id>/:

1. review_queue.csv: ghi image_id, nguồn, source_split, vấn đề, overlay,
   group_id nếu có. Ưu tiên các ví dụ đại diện của lớp 0: Void trong Policenta,
   nhãn rỗng hoặc lỗi định dạng, các nhóm gần trùng chéo split gồm DG001, và
   các ví dụ lớp 0: 100- O-O-S hoặc ảnh ghép trong FYP. Ghi phần nào bắt buộc
   xem trước khi đưa ảnh hoặc nhóm vào dataset. Mẫu đại diện giúp thống nhất
   cách rà, không tự động xác nhận các ảnh chưa xem.
2. labeling_rules.md: đề xuất quy tắc khoanh vùng trống trong mặt kệ, kèm ảnh
   đối chiếu cho khe hở tự nhiên, hàng lùi, vùng che khuất và trường hợp nằm
   ngoài kệ. Ghi rõ các quy tắc hoặc ánh xạ còn chờ người dùng xác nhận.
3. review_log.csv: mẫu ghi ID ảnh hoặc nhóm, quyết định, người duyệt, ngày,
   lý do, đường dẫn bằng chứng hoặc nhãn sửa nếu có. Quyết định ảnh có thể là
   keep_positive, confirm_negative, relabel hoặc quarantine. Quyết định nhóm
   có thể là keep_one, group_together, distinct hoặc quarantine. Quan hệ nhóm
   chưa xác minh hoặc nhãn chưa duyệt giữ trạng thái pending.

Tái dùng overlay đã audit. Khi cần sửa hoặc tạo nhãn, chỉ ghi vào bản làm việc
và chỉ thực hiện phần đã duyệt. Không coi nhãn rỗng hoặc thiếu là âm tính nếu
chưa xác nhận bằng mắt. Không ánh xạ cả lớp chỉ từ tên hoặc vài ví dụ.

Hoàn thành khi mở được ảnh/overlay từ hàng đợi, có log để người rà sử dụng và
ghi rõ những quyết định đang chờ. Chuyển sang Prompt 3B khi đủ điều kiện khóa dữ liệu.
```

<a id="prompt-3b"></a>
## Prompt 3B — Dùng quyết định đã duyệt để khóa dataset

```text
Chạy Prompt 3B khi có nhật ký rà đã duyệt và quy tắc gán nhãn được xác nhận.
public_v0 là bản Policenta đã khóa cho lượt chạy thử kỹ thuật. Với đợt mở rộng
chỉ dùng Policenta v15 đã được duyệt, tạo policenta_reviewed_v1 và giữ nguyên
public_v0. Đọc manifest nhãn làm việc của lượt rà tương ứng. Chỉ chọn ảnh có
nhãn dương hoặc âm đã chốt và vượt qua kiểm tra nhóm. Ghi lý do loại các ảnh
còn nháp, còn nghi vấn, chưa duyệt hoặc cách ly.

Kế thừa đúng danh sách test, byte ảnh và nhãn đã khóa của public_v0. Đối chiếu
SHA-256 của từng ảnh và nhãn với manifest gốc. Ghi nguồn test, hash manifest
và hash tệp khóa public_v0 trong phiên bản mới. Kiểm tra test bằng hash và
metadata ở bước này.

Giữ nguyên raw. Áp dụng đúng ánh xạ sang empty_space và ghi các thay đổi nhãn.
Giữ split nguồn nếu sạch. Nếu phải chia lại theo nhóm, ghi source_split và
đánh dấu custom split. Không cho một nhóm cùng buổi, video hoặc gần trùng lọt
vào nhiều split. Giữ ngoài train/val mọi ảnh test, ảnh cùng nhóm và ứng viên
cùng nhóm test chưa phân giải. Đối chiếu các liên kết nhóm theo cả hai chiều
và giữ nguyên quan hệ nhóm khi dùng lại test. Chỉ augment train sau khi chia.

Lưu phiên bản dưới data/processed, cùng data.yaml, manifest truy được về
nguồn, group_id, hash ảnh/nhãn, tệp khóa và dataset card. Ghi cách tái tạo,
quyết định giữ/loại và giới hạn Stretch 416 của Policenta. Kiểm tra lại
ảnh/nhãn, class, box, group/split, overlay train/val và số ảnh/box của từng tập.
Chỉ khóa khi tất cả kiểm tra đạt.

Không ghi đè public_v0 đã khóa. Chỉ tạo public_v1 khi cả Policenta và FYP đạt
yêu cầu audit, nhãn và giấy phép, đồng thời đã xử lý nhóm trùng chéo nguồn/split.
Ghi mục chưa đạt nếu bộ ảnh được chọn chưa vượt qua kiểm tra. Chưa train.
```

<a id="prompt-4"></a>
## Prompt 4 — Chạy thử pipeline huấn luyện

```text
Chỉ chạy bước này khi tôi giao riêng và đã có phiên bản public đã khóa.
Kiểm tra GPU/driver/Python thực tế rồi chọn torch, torchvision và Ultralytics
tương thích. Dùng nguyên tắc trong WINDOWS_STORAGE. Ghi phiên bản, nguồn cài,
pip check và một phép tính CUDA chạy thật trong .venv dự án. Không đổi driver.

Nếu cần tải trọng số chính thức, lưu bằng đường dẫn tuyệt đối dưới
models/pretrained, ghi nguồn và hash. Kiểm tra các bộ nạp để tránh tải ngầm
vào thư mục khác. Không dùng tên model trần hay weights mặc định online.

Chạy thử YOLO11n và baseline SSDLite320–MobileNetV3 Large với batch nhỏ trên
train/val. Dùng cùng manifest. Adapter SSDLite đổi YOLO xywh chuẩn hóa sang
xyxy pixel ảnh gốc, ánh xạ empty_space từ 0 sang foreground 1, giữ 0 cho
background nội bộ. Ảnh âm tính đã duyệt có box/nhãn rỗng. Kiểm tra overlay
trước/sau đổi tọa độ. Quy mọi box dự đoán về hệ pixel ảnh gốc đã thống nhất
hướng, tránh đổi hai lần theo preprocessing.

Hoàn thành khi có log đọc dữ liệu, loss hữu hạn, checkpoint, suy luận lại
và ảnh overlay đúng tọa độ. Lưu trong run riêng ở outputs/train. Đây là
bằng chứng kỹ thuật. Chưa mở final test hoặc dùng kết quả thử làm số đồ án.
```

<a id="prompt-5"></a>
## Prompt 5 — Chuẩn bị bộ ảnh kiểm thử PS MART

```text
Rà ảnh PS MART theo manifest batch_001 và contact sheet trong PROJECT_STATUS.
Có thể chuẩn bị bước này song song với audit public. Cần xác nhận nhóm ảnh theo
buổi/video, ảnh gần trùng, góc nhìn và điều kiện chụp. Không tự suy tên sản
phẩm, mã kệ hoặc buổi chụp nếu chưa có bằng chứng. Giữ ảnh gốc và dữ liệu riêng.

Chuẩn hóa nhãn empty_space đã được xem thủ công trên bản data/working.
Kiểm tra overlay và nhãn âm tính. Có thể dùng Labelme khi được giao cài đặt,
chuyển rectangle sang YOLO TXT và kiểm tra ảnh sau chuyển đổi. Nếu ít nhóm
độc lập, giữ cả bộ phù hợp để kiểm tra riêng và báo phạm vi quan sát. Chỉ
đề xuất mixed_v1 nếu có đủ nhóm độc lập để chia và có nhãn đã xác nhận. Giữ
public_test và psmart_test riêng. Ảnh PS MART giữ để test không dùng chỉnh
ngưỡng hoặc mô hình.

Đầu ra: manifest cập nhật và đề xuất giữ riêng hoặc chia theo nhóm có lý do.
Ảnh thử detector không cần đăng ký kệ. Với luồng bổ sung theo slot, chỉ đăng
ký planogram từ dữ liệu thật và gán nhãn slot độc lập theo template. HOG+SVM
chỉ thực hiện nếu có crop slot căn chỉnh và nhãn của cả hai trạng thái.
```

<a id="prompt-6a"></a>
## Prompt 6A — Huấn luyện và so sánh ba detector

Lượt kế tiếp dùng Policenta riêng. Kết quả đã đo trên `public_v5` nằm trong sổ thực nghiệm.

```text
Khi triển khai lượt năm lớp, dùng bản khóa data/processed/policenta_void_g1_g5_v2
với 682 ảnh train, 197 validation và 112 test. 54 ảnh liên quan nhóm test thuộc
tập đối chiếu bổ sung. Kiểm tra từ PowerShell trong workspace.
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison --dataset policenta_void_g1_g5_v2 preflight
& '.\scripts\project-python.ps1' -B -m src.psmart.run_detector_comparison --dataset policenta_void_g1_g5_v2 smoke
Lượt smoke gồm 12 ảnh train và 12 ảnh validation, không dùng cho kết luận mô hình.
Dùng pilot cho một epoch trên split phát triển đầy đủ hoặc train --epochs N cho
lượt huấn luyện chính thức. Dùng cùng tham số --dataset cho pilot, train, test và latency.
Các anchor nền nằm trong vùng bỏ qua không tính loss. Ảnh không có khung thuộc
năm lớp không sinh mục tiêu nền và không tính dự đoán vào điểm chấm. Khi chấm,
bỏ qua dự đoán có ít nhất nửa diện tích trong một vùng mơ hồ nếu không khớp
vị trí với nhãn đã biết. Các lỗi nhầm lớp và dự đoán trùng quanh nhãn chuẩn vẫn được tính.
Dùng chung phiên bản và danh sách train, val, test trong manifest cho
B1 SSDLite320–MobileNetV3 Large, E1 YOLO11n và E2 YOLO11s.
Nhãn train G1–G5 lấy từ Void nguồn. Ghi phạm vi này khi chấm và báo cáo.
Fine-tune từ trọng số detection có sẵn bằng pipeline đã chạy thử.
Hai YOLO dùng cùng imgsz đã chọn. Ghi độ phân giải 320 × 320 của SSDLite và
preprocessing thực tế. Diễn giải chênh lệch theo toàn bộ cấu hình.

Chọn checkpoint và ngưỡng từ validation rồi khóa. Dự đoán trên cùng danh sách
test đã gán nhãn, giữ riêng theo nhóm. Chấm tất cả box trong hệ tọa độ pixel
ảnh gốc đã thống nhất hướng với cùng evaluator và quy tắc ghép. Báo mAP50,
mAP50–95, Precision/Recall/F1 và số khung chuẩn theo lớp với ngưỡng từ validation.
Báo khả năng tìm khung độc lập với tên lớp và ma trận nhầm nhóm trên các khung đã ghép.
Báo Recall G1 với cạnh ngắn dưới 32 px khi quy về ảnh 640 px và số dự đoán G1 nhầm.
Ghi phạm vi nhãn một phần và số vùng bỏ qua khi diễn giải tỷ lệ báo nhầm.
Kết quả public và PS MART báo riêng. Chỉ đo theo slot khi có ground truth
slot độc lập. Ghi ca bỏ sót, báo nhầm và tỷ lệ không đủ quan sát nếu có.

Đo model latency và end-to-end latency riêng. Dùng cùng máy, thiết bị,
precision, batch 1, warm-up, ảnh đo và phạm vi đo. Đồng bộ GPU khi đo.
Nếu so trên mẫu ngẫu nhiên từ tập test, ghi tập nguồn, seed hoặc danh sách
ID đã chốt và dùng chung cho cả ba. Ảnh demo ngẫu nhiên chưa gán nhãn chỉ dùng
quan sát. Không dùng test hoặc demo để chọn lại ngưỡng và mô hình.

Đầu ra: run riêng với config, dataset/manifest hash, seed, số bước thực,
checkpoint, predictions và log. Ghi bảng kết quả có link tới bằng chứng
trong sổ thực nghiệm và hiển thị các bảng khi báo kết quả. Đặt SSDLite ở
hàng baseline. Bảng huấn luyện ghi số epoch thực chạy, epoch tốt nhất và
thời lượng. Bảng chất lượng ghi mAP50, mAP50–95, Precision, Recall, F1 và
chênh lệch mAP50–95 so với baseline. Báo điểm cho validation và test trên
dữ liệu tương ứng. Bảng tốc độ ghi median và p90, đơn vị ms/ảnh.
So tác động của cách gắn nhãn bằng cùng ảnh train, cùng cấu hình và cùng bộ chấm.
Để đối chiếu checkpoint lịch sử với checkpoint mới, chấm cả hai trên cùng ảnh
và đúng một phiên bản nhãn. Giữ ngưỡng lịch sử đã lưu nếu chỉ chấm lại dự đoán.
```

<a id="prompt-6b"></a>
## Prompt 6B — Tích hợp và nghiệm thu demo

```text
Dựng hoặc hoàn thiện FastAPI và giao diện HTML/CSS/JS responsive theo MASTER_PLAN.
Chọn detector cho demo bằng kết quả validation đã ghi. Luồng chính: tải một
ảnh kệ mới, chọn vùng kệ nếu cần, xem các khung nghi trống, đánh dấu từng khung
là Cần kiểm tra hoặc Báo nhầm, rồi xem số vùng đã xác nhận. Nếu có ROI, lọc
khung sau suy luận trong tọa độ ảnh chụp. Giữ ảnh detector đúng hướng và đúng
tiền xử lý như khi train/val. Ảnh bất kỳ của kệ bán lẻ trong luồng này không
cần shelf_id, ảnh tham chiếu hoặc sơ đồ sản phẩm.

Phân biệt chưa có model, ảnh lỗi hoặc không đủ thông tin, và chưa phát hiện
vùng trống. Hiển thị theo log/dự đoán thật; dữ liệu minh họa phải ghi rõ.
Giữ khung gốc và trạng thái xác nhận, không tự dùng phản hồi làm nhãn train.
Nếu làm lịch sử, lưu ảnh và kết quả theo lần kiểm tra cùng phiên bản model.
Chỉ thêm gợi ý tên hàng cho kệ đã đăng ký có planogram thật và căn chỉnh
được ảnh. Giữ phiên bản planogram trong lịch sử của luồng đó.

Nghiệm thu trên giao diện điện thoại: tải ảnh mới chưa thấy khi train, ảnh
không có khung, hai trạng thái xác nhận, ROI cùng tọa độ khung, ảnh lỗi và
trạng thái chưa có model. Kiểm tra số vùng đã xác nhận đổi đúng khi bỏ báo
nhầm. Nếu chưa có trọng số, chỉ nghiệm thu phần khung ứng dụng và báo rõ
phần suy luận thật chưa đạt. Không suy ra SKU, số lượng thiếu hay tồn kho
từ khung vùng trống. Lưu bằng chứng chạy thật cho bộ báo cáo.
```

<a id="prompt-7"></a>
## Prompt 7 — Hoàn thiện bài nộp

```text
Tổng hợp code, tài liệu chạy lại, slide và demo từ bằng chứng đã có. Rà
nguồn dữ liệu, giấy phép, annotation guide, split manifest, checkpoint/config,
bảng kết quả và ví dụ đúng, bỏ sót, báo nhầm. Đặt link từ từng chỉ số tới run
nguồn. Ghi rõ giới hạn về kệ/cửa hàng chưa thấy và phạm vi ảnh PS MART đã kiểm
thử. Phân biệt demo ảnh ngẫu nhiên với tập có nhãn dùng để báo điểm.

Chạy lại hướng dẫn trên môi trường dự án và thử luồng tải ảnh kệ mới, xem
khung, xác nhận/báo nhầm. Nếu có planogram thật, có thể minh họa luồng kệ đã
đăng ký riêng. Chuẩn bị ảnh hoặc video dự phòng. Tách code nhỏ khỏi dữ liệu
và trọng số lớn. Không đưa token, cache, venv hay ảnh chưa được phép chia sẻ.

Đầu ra: hướng dẫn tái lập, báo cáo, slide, demo và danh sách việc chưa hoàn
thành có lý do. Cập nhật PROJECT_STATUS từ bằng chứng thực tế.
```

## Mẫu dữ liệu dùng chung

| Mẫu | Cách dùng |
|---|---|
| [image_manifest.csv](../templates/image_manifest.csv) | Một dòng mỗi ảnh, giữ nguồn, đường dẫn tương đối, source_split, split, group_id và trạng thái nhãn. Nhập PS MART thêm import_batch và review_id để tra ảnh. |
| [slot_review.csv](../templates/slot_review.csv) | Một dòng mỗi cặp ảnh–slot. Người rà xác nhận visible_gap, no_gap_observed hoặc not_observable. |
| [source_record.example.json](../templates/source_record.example.json) | Ghi bằng chứng quan sát ở data/provenance. Giữ giá trị chưa biết ở trạng thái chưa xác nhận. |
| [planogram.example.json](../templates/planogram.example.json) | Mẫu dành cho luồng kệ đã đăng ký. Điền dữ liệu thật, kiểm tra hình học và phiên bản trước khi kích hoạt. |
