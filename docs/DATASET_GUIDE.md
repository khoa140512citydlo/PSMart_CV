# Hướng dẫn xây dựng dataset cho PS MART Shelf AI

## Bản đang dùng · Policenta V3

Dùng riêng Policenta v15, giữ nguyên hình học của 7.057 dòng Void và split tùy chỉnh của 1.045 ảnh V2. [Khóa V3](../data/processed/policenta_void_3class_v3/lock.json) đi cùng [tra cứu ảnh và nhãn](../data/processed/policenta_void_3class_v3/tra_cuu.html). Phân loại từng dòng có sẵn thành G1 Trống thật, G2 Hở giữa, G3 Hở trên hoặc ghi rõ lý do bỏ qua hay loại sai đối tượng. Không thêm Void.

| Tập | Số ảnh lưu | Số ảnh dùng chính | G1 | G2 | G3 |
|---|---:|---:|---:|---:|---:|
| Train | 682 | 612 | 1.755 | 145 | 1.083 |
| Validation | 197 | 179 | 427 | 43 | 347 |
| Test | 112 | 106 | 349 | 38 | 146 |
| Liên quan test | 54 | 0 | 176 | 10 | 94 |

Rà bằng tác nhân AI, kiểm tra lặp 583 Void, đã phân xử 187 bất đồng. Chưa có xác nhận âm tính toàn ảnh của người rà. Không đổi ảnh chưa rõ thành nền, không chia lại nhóm. Các quy trình cũ có thao tác thêm khung, đổi nhãn hoặc trộn nguồn chỉ dùng để tra lịch sử.

[Dữ liệu và cách gắn nhãn](POLICENTA_V3_DATA.md) · [Thử nghiệm A–D](POLICENTA_V3_TRIALS.md) · [Bảng điểm và phân tích lỗi](POLICENTA_V3_RESULTS.md) · [Lệnh tái kiểm tra](POLICENTA_V3_RUNBOOK.md)

---

## Hồ sơ lịch sử V2 và các phiên bản trước

Các mô tả và số đo từ đây trở xuống phản ánh trạng thái tại thời điểm ghi nhận. Dùng hướng dẫn V3 ở đầu trang cho phiên bản hiện tại.

**Dự án:** Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng.  
**Thư mục ví dụ trên máy người dùng:** `D:\PSMart_CV`  
**Đối chiếu nguồn công khai:** 04/12/2026.

Policenta v15 và FYP v4 đã được audit kỹ thuật trên máy dự án. `public_v0` là bản chạy thử. `policenta_approved/v002` là bản dùng Policenta cho lượt huấn luyện đối chiếu kế tiếp. `public_v1` là lựa chọn khi cần thử nghiệm trên dữ liệu gộp hai nguồn đã chốt nhãn. [Tiến độ và bằng chứng](PROJECT_STATUS.md) · [Dataset card v002](../data/processed/policenta_approved/v002/dataset_card.md) · [Dataset card public_v1](../data/processed/public_v1/dataset_card.md)

**`public_v0` giữ nguyên split nguồn của từng ảnh được chọn.** Quyết định rà có trong [gói `public_review_001`](../data/working/label_review/public_review_001/labeling_rules.md). Xem [dataset card](../data/processed/public_v0/dataset_card.md) để biết cách tái tạo, kiểm tra và xử lý nhóm liên quan.

## 1. Chốt nhiệm vụ dữ liệu trước

Phiên bản đầu chỉ huấn luyện phát hiện **vùng kệ trống nhìn thấy**, dùng một lớp chuẩn `empty_space`. Có thể thử detector bằng ảnh mới của kệ bán lẻ thông thường, kể cả kệ chưa đăng ký. Nếu ảnh căn chỉnh được với sơ đồ của kệ đã đăng ký, phần mềm có thể nêu mặt hàng dự kiến theo vị trí. Với ảnh thiếu thông tin sơ đồ, phần mềm chỉ hiển thị vùng trống.

Kế hoạch phiên bản dữ liệu:

| Phiên bản | Thành phần | Mục đích |
|---|---|---|
| `public_v0` | 60 ảnh Policenta đã chuẩn hóa và khóa | Kiểm tra pipeline, huấn luyện thử, phát hiện lỗi dữ liệu |
| `policenta_reviewed_v1` | 216 ảnh đã khóa, gồm 144 train, 52 validation và 20 test kế thừa từ `public_v0` | Bản khóa ban đầu của Policenta |
| `policenta_approved/v001` | 266 ảnh phát triển đã duyệt, gồm 188 train, 65 validation và 13 giữ riêng. Kế thừa 20 ảnh test từ `public_v0`. | Bản khóa trước của bộ Policenta đã chốt nhãn. |
| `policenta_approved/v002` | 930 ảnh phát triển do người dùng chốt, gồm 684 train, 203 validation và 43 giữ riêng theo nhóm cảnh có liên hệ với test. Kế thừa 20 ảnh test từ `public_v0`. | So sánh ba detector trên cùng phiên bản. |
| `fyp_approved/v001` | Bộ chung gồm 356 ảnh FYP đã chốt theo lượt xác nhận, với một đại diện cho mỗi nhóm trùng byte. | Lưu ảnh và nhãn FYP đã chốt tại một nơi. [Danh mục và nguồn nhãn](../data/processed/fyp_approved/v001/dataset_card.md) |
| `public_v1` | 749 train, 214 validation và 20 test từ `public_v0`. Hai tập phát triển dùng ảnh đã chốt của Policenta và FYP v4. | Thử nghiệm trên bản gộp sau khi khóa nhóm ảnh liên quan. [YAML](../data/processed/public_v1/data.yaml) · [Manifest](../data/processed/public_v1/manifest.csv) |
| `public_test/v001` | 162 ảnh test nguồn, gồm 112 Policenta và 50 FYP, với 152 ảnh đại diện SHA-256. | Đánh giá mở rộng sau khi đã khóa checkpoint và ngưỡng trên validation. [Hồ sơ tập test](../data/processed/public_test/v001/dataset_card.md) |
| `public_v2` | 2.302 tệp ảnh, gồm 749 train, 214 validation, 162 test, 279 giữ theo nhóm cảnh và 898 Retail v2 chờ chốt nhãn. | Bộ dữ liệu tổng. Cấu hình mô hình dùng các tập đã khóa của Policenta và FYP. Thư mục `retail_review/` chứa ảnh đánh số, nhãn nguồn và nhãn làm việc. [Hồ sơ bản tổng](../data/processed/public_v2/dataset_card.md) · [Danh mục toàn bộ](../data/processed/public_v2/collection.csv) |
| `public_v3` | 787 train, 234 validation và 162 test. Bổ sung 58 ảnh Retail v2 và 96 khung nhóm 1. | Bản tổng chốt Retail theo lô, dùng nhãn nhóm 1 có căn cứ từ nguồn hoặc đã xem trực quan. 840 ảnh Retail có trạng thái giữ riêng trong bộ tổng. [Hồ sơ bản chốt](../data/processed/public_v3/dataset_card.md) · [Sổ quyết định Retail](../data/processed/public_v3/retail/README.md) |
| `public_v4` | 1.872 cặp ảnh–nhãn, gồm 1.309 train, 388 validation và 175 test. | Bộ chung có Policenta, FYP và Retail trong cả ba tập. Retail dùng kết quả rà trực quan và nhãn nguồn đã chấp nhận theo lô. [Hồ sơ bộ chung](../data/processed/public_v4/dataset_card.md) · [Cấu hình YOLO](../data/processed/public_v4/data.yaml) |
| `public_v5` | 1.923 cặp ảnh–nhãn, gồm 1.344 train, 398 validation và 181 test. | Bản khóa mới nhất của bộ ba nguồn. Thêm 51 ảnh âm tính Retail đã xác nhận theo lô và kế thừa toàn bộ ảnh–nhãn của `public_v4`. [Hồ sơ bộ dữ liệu](../data/processed/public_v5/dataset_card.md) · [Danh sách bổ sung](../data/processed/public_v5/negative_additions.csv) |
| `mixed_v1` (có điều kiện) | Phiên bản public đã khóa và ảnh PS MART đủ điều kiện huấn luyện | Chỉ cân nhắc sau khi kiểm kê, gán nhãn và xác nhận có đủ nhóm ảnh độc lập |

Bằng chứng từ dữ liệu công khai chỉ áp dụng cho tập đã đánh giá. Kiểm chứng tại cửa hàng cần ảnh thực tế và báo cáo riêng.

## 2. Nguồn công khai và trạng thái

Nguồn chính: [Empty shelf detection – Policenta](https://universe.roboflow.com/policenta/empty-shelf-detection). Trang dự án công bố giấy phép CC BY 4.0 và hai lớp: `Empty-space` cùng một lớp có tên là dấu nháy đơn `'`.

Phiên bản được đề xuất: [v15 – Version 13 1050 img no augmentation](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15). Lưu ý **v15 là ID phiên bản**, còn “Version 13…” là tên tác giả đặt.

Thông tin công bố: **1.050 ảnh**, gồm 731 train, 207 validation, 112 test; Auto-Orient; kéo giãn về 416 × 416; không áp dụng augmentation tạo thêm ảnh. Nâng ảnh đã kéo giãn lên 640 × 640 không khôi phục chi tiết đã mất.

ZIP Policenta thực nhận có **1.045 ảnh** đọc được: 727 train, 206 validation, 112 test. YAML trong ZIP chỉ có lớp `0: Void`, còn README đi kèm mô tả nhãn `Empty-space`. Ánh xạ lớp và độ đầy đủ của nhãn đang chờ duyệt. Xem [báo cáo Policenta](../outputs/audits/policenta_v15_20261204T135612Z_777c7ec0/report.json) và [hồ sơ nguồn](../data/provenance/policenta_v15.source.json).

Ứng viên thứ hai là [FYP – Supermarket Empty Shelf Detector v4](https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4). Trang phiên bản liệt kê 497 ảnh (350 train, 97 validation, 50 test) và giấy phép CC BY 4.0. Audit trên ZIP và export thực nhận đếm được **497/497 ảnh JPEG 640 × 640** đọc được, 497 tệp nhãn, đúng các số theo split này. YAML khai báo lớp `0: 100- O-O-S`. Giấy phép CC BY 4.0 có trong YAML và README. 497 là số tệp ảnh, cần xử lý 99 cặp trùng byte trước khi xác định số mẫu sử dụng. Xem [audit FYP](../outputs/audits/fyp_v4_20261204T165933Z_edb8e16b/report.json).

Ứng viên bổ sung **Retail Shelf Object Detection v2** có 1.148 ảnh thực nhận, trong đó 960 ảnh có `empty` và 188 ảnh chỉ có `object`. Bản xuất trộn tọa độ khung và đa giác cho `empty`. Đợt lọc đã giữ 898 ảnh và nhãn nguồn trong `data/working/label_review/retail_v2_dedup_001/`. Danh mục giữ split nguồn và ghi trạng thái chờ rà nhãn. Duyệt ngữ nghĩa và độ đầy đủ của nhãn rồi mới chuẩn hóa các vùng đạt yêu cầu. [Manifest đã lọc](../data/manifests/retail_v2_dedup_001.csv) · [Kết quả audit](../outputs/audits/retail_shelf_v2_20261210T201707Z_ad983fa5/assessment.md) · [Hồ sơ nguồn](../data/provenance/retail_shelf_v2.source.json)

## 3. Các bước tải ZIP và giữ nguồn

1. Mở trang phiên bản của nguồn cần audit và ghi lại tên phiên bản, số ảnh, preprocessing và augmentation công bố.
2. Chọn **Download Dataset**, chọn tải dataset về máy. Nếu trang yêu cầu đăng nhập, sử dụng tài khoản của bạn.
3. Chọn định dạng **YOLOv8 hoặc YOLOv11 detection**, có nhãn TXT và cấu hình YAML. Tên định dạng xuất không bắt buộc bạn chỉ được huấn luyện đúng một phiên bản YOLO.
4. Chọn **Download as ZIP**. Không cần dùng dịch vụ train hoặc inference đám mây cho bước này.
5. Lưu từng ZIP tại thư mục riêng trong workspace trên ổ D:

| Nguồn | Đường dẫn nhận ZIP và bản giải nén |
|---|---|
| Policenta v15 | `data/raw/public/policenta_v15/` |
| FYP v4 | `data/raw/public/fyp_v4/` |

Tạo thư mục lưu nguồn bằng PowerShell nếu chưa có:

```powershell
New-Item -ItemType Directory -Path 'D:\PSMart_CV\data\raw\public\policenta_v15' -Force
```

Nếu trình duyệt tự tải vào Downloads trên C, chuyển ZIP sang vị trí trên D rồi kiểm tra file đã có đầy đủ. Có thể đặt trình duyệt hỏi vị trí lưu cho lần tải tiếp theo.

Tính mã kiểm tra ZIP:

```powershell
Get-FileHash -LiteralPath 'D:\PSMart_CV\data\raw\public\policenta_v15\policenta_v15_yolo.zip' -Algorithm SHA256
```

Giải nén vào thư mục mới:

```powershell
Expand-Archive -LiteralPath 'D:\PSMart_CV\data\raw\public\policenta_v15\policenta_v15_yolo.zip' -DestinationPath 'D:\PSMart_CV\data\raw\public\policenta_v15\export'
```

Thay đường dẫn ví dụ bằng tên ZIP thực. Giải nén mỗi nguồn vào thư mục mới của chính nguồn đó. Giữ nguyên ZIP, ảnh, README, giấy phép, YAML và nhãn nguồn. Mọi chỉnh sửa phải tạo bản dẫn xuất ngoài `raw`.

Ghi lại URL, tác giả, giấy phép công bố, phiên bản, ngày tải, định dạng xuất và SHA-256 vào hồ sơ nguồn. Khi báo cáo, ghi rõ dataset đã được làm sạch hoặc sửa nhãn như thế nào. Quy trình tải chính thức: [Roboflow – Download a Universe Dataset](https://docs.roboflow.com/universe/download-a-universe-dataset).

## 4. Yêu cầu Codex kiểm tra dữ liệu, chưa huấn luyện ngay

Codex cần đọc `data.yaml` của từng ZIP. Ghi class ID, tên, nguồn và phiên bản cùng nhau vì các nguồn có thể dùng chung ID cho các lớp khác nhau.

Công cụ dùng Policenta v15 mặc định và chọn nguồn bằng `--source fyp_v4` cho FYP. Với ZIP chưa giải nén, thêm `--extract`. Để tái chạy audit FYP với thư mục thực tế và đối chiếu từng tệp trong ZIP, dùng PowerShell:

```powershell
& '.\scripts\project-python.ps1' -m src.psmart.audit --source fyp_v4 --export 'data/raw/public/fyp_v4/Supermarket Empty Shelf Detector.v4i.yolov8' --verify-archive
```

Nếu đã giải nén đúng vào `export`, bỏ `--extract` để chỉ đọc nguồn. Nếu đã giải nén vào thư mục khác, truyền `--export <thư-mục-đã-giải-nén>`. Khi có nhiều ZIP, chọn tệp bằng `--archive <đường-dẫn-ZIP>`. Nếu biết ngày tải thực tế, thêm `--downloaded-at YYYY-MM-DD`.

Công cụ tạo một lượt riêng trong `outputs/audits`. Mở `report.json` để xem số liệu kỹ thuật và `review_queue.csv` để tìm ảnh cần xem. Cột `overlay` trỏ đến ảnh tính từ thư mục của lượt đó. Ảnh lỗi không mở được có thể để trống cột này. Xem `unmatched_labels.csv` để rà nhãn mồ côi và `near_duplicate_candidates.csv` để so các cặp gần trùng chéo tập. Hồ sơ `source_record.json` và `image_manifest_draft.csv` là đầu ra của lượt audit. Manifest giữ split nguồn và để trống split chính thức cho đến khi có quyết định ở [Prompt 3B](CODEX_PROMPTS.md#prompt-3b).

Công cụ đã chạy trên từng nguồn public thực tế. Để tái chạy kiểm tra trùng trên mọi nguồn và split đã có, dùng `& '.\scripts\project-python.ps1' -m src.psmart.compare_raw`. Xem [báo cáo chung và danh sách cặp](../outputs/audits/duplicate_check_20261204T165940Z_7709e8/report.md).

Audit cần kiểm tra:

- Ảnh mở được; định dạng, chiều rộng, chiều cao và số lượng thực nhận.
- Ghép đúng ảnh với nhãn; file nhãn mồ côi, ảnh thiếu nhãn, ảnh không có box.
- Mỗi dòng detection có đúng năm giá trị: `class_id x_center y_center width height`.
- Class ID hợp lệ; tọa độ hữu hạn; chiều rộng/cao dương; hộp nằm trong ảnh sau quy đổi.
- Số box theo lớp, số box mỗi ảnh, box rất nhỏ hoặc lớn bất thường.
- Ảnh trùng chính xác và ứng viên gần trùng trong cùng nguồn, giữa các nguồn, trong cùng split và giữa các split. Xem mục 6 để xử lý theo nhóm.

Theo [định dạng YOLO chính thức](https://docs.ultralytics.com/datasets/detect/), tọa độ box được chuẩn hóa theo kích thước ảnh, class ID bắt đầu từ 0. Ảnh không có đối tượng có thể không có TXT; vì vậy thiếu TXT **không tự chứng minh** ảnh hỏng, nhưng cũng không tự chứng minh đó là ảnh âm tính hợp lệ.

Xuất overlay cho mẫu đại diện của từng nguồn và split, cùng toàn bộ ảnh có lớp chưa rõ, thiếu nhãn, nhãn rỗng hoặc lỗi được phát hiện. Kiểm tra trực quan box có khoanh đúng vùng kệ trống và có bỏ sót vùng trống mục tiêu nào không.

## 5. Giải quyết lớp lạ và thống nhất cách gán nhãn

Đợt gán nhãn lại dùng sáu nhóm để rà Policenta, FYP và PS MART. Rà tất cả kệ đủ rõ trong ảnh và xuất duy nhất nhóm 1 thành khung lớp empty_space. Mở ảnh gốc trước để tự phân loại rồi đối chiếu nhãn nguồn sau khi đã ghi nhận lượt đầu. [Quy tắc sáu nhóm](../data/working/label_review/relabel_001/labeling_rules.md) · [Lô rà thử 10 ảnh](../data/working/label_review/relabel_001/pilot.md)

Mỗi ánh xạ sang `empty_space` cần bằng chứng về ngữ nghĩa và độ đầy đủ của nhãn trên ảnh. Rà lớp `Void` trong Policenta v15 và mọi lớp thực nhận trong FYP v4 theo cùng chính sách. Kiểm tra các nhãn khác tên hoặc đáng ngờ nếu chúng xuất hiện trong ZIP. Ảnh thiếu nhãn hoặc nhãn rỗng chỉ được xem là âm tính sau khi người rà soát xác nhận.

| Trường hợp sau kiểm tra | Cách xử lý |
|---|---|
| Nhãn đúng vùng trống và đầy đủ theo quy tắc | Ánh xạ sang `empty_space`, ghi lại thay đổi |
| Có vùng trống mục tiêu bị bỏ sót | Bổ sung nhãn rồi kiểm tra lại, hoặc cách ly ảnh |
| Box sai nhưng sửa được | Gán nhãn lại và kiểm tra lần nữa |
| Không xác định được ý nghĩa hoặc ảnh khó đánh giá | Cách ly khỏi phiên bản dùng huấn luyện |
| Ảnh thực sự không có vùng trống mục tiêu | Giữ làm âm tính sau xác nhận |

Không xóa một box chưa hiểu rồi coi vùng đó là nền. Nếu đó thực sự là vùng trống, việc làm này tạo nhãn thiếu.

### Quy tắc gán `empty_space`

Gán `empty_space` cho phần chỗ trưng bày đang bỏ trống và nhìn thấy được. Dựa vào mặt kệ, đáy giỏ, vách ngăn hoặc cách xếp liền kề để nhận ra vị trí bày. Nếu một ô còn hàng và có một phần chỗ bày trống rõ, chỉ khoanh phần trống. Hàng xếp thấp hoặc ít lớp phía sau được rà theo phần chỗ bày nhìn thấy.

| Tình huống | Cách xử lý |
|---|---|
| Hàng lùi vào trong | Chỉ khoanh phần trước khi có căn cứ đó là chỗ bày hàng bị trống. Nếu dải trống là mép kệ chừa đều theo cách bày thì bỏ qua. Trường hợp chưa phân biệt được giữ `pending`. |
| Khe tự nhiên, khoảng hở phía trên hàng, đoạn đầu kệ chừa theo cách bố trí | Để ngoài nhãn, cùng với thanh kệ, sàn, lối đi và vùng ngoài kệ. |
| Một khoảng trống liền nhau | Dùng một khung. Tách khung nếu có hàng hoặc vách ngăn chen giữa, nếu ở tầng khác nhau hoặc ở ngăn tủ khác nhau. |
| Ảnh chụp xiên | Chọn hình chữ nhật vừa đủ phủ vùng mục tiêu thấy được. Dùng mép hàng liền kề và mặt đỡ của tầng kệ để kiểm tra biên. |
| Che khuất hoặc phản xạ mạnh | Ghi phần khó quan sát. Giữ ảnh `pending` nếu phần khó quan sát làm chưa thể xác nhận nhãn đã đủ trong phạm vi rà. |

Với ảnh có nhiều kệ, xác định phạm vi trước khi duyệt nhãn. Có thể rà mọi kệ đủ rõ trong ảnh hoặc chọn trước vùng kệ chính. Dùng đúng phạm vi ấy để xác nhận nhãn và đối chiếu dự đoán của các mô hình. Ghi phạm vi vào hồ sơ đánh giá.

Một ảnh dương tính cần đủ khung cho tất cả vùng trống thuộc phạm vi rà. Ảnh âm tính cần người rà xác nhận toàn phạm vi quan sát được không có vùng mục tiêu. Bác một khung chỉ quyết định về khung đó. Nếu còn vùng chưa rõ, giữ ảnh ở trạng thái `pending` và lưu các khung đã xác nhận dưới dạng nháp. `empty_space` là lớp detector duy nhất. Nếu cần vùng bỏ qua khi chấm hoặc huấn luyện, quy tắc xử lý vùng đó phải được triển khai và áp dụng nhất quán.

### Chuẩn bị lượt rà và ghi quyết định

1. Mở [báo cáo Policenta](../outputs/audits/policenta_v15_20261204T135612Z_777c7ec0/report.json) và các overlay tương ứng. Ưu tiên ảnh có nhãn thiếu, rỗng, sai định dạng hoặc box đáng ngờ. Lấy thêm mẫu từ từng split để đối chiếu nhãn `Void` với vùng trống thật và kiểm tra các vùng bị bỏ sót.
2. Xem [báo cáo trùng chung](../outputs/audits/duplicate_check_20261204T165940Z_7709e8/report.md) để mở từng cặp ảnh, nhãn và split nguồn. Ưu tiên 5 cặp Policenta–FYP có số dòng nhãn khác nhau, trong đó nhóm `DG001` chứa ảnh test Policenta và ảnh validation FYP. Khi xác nhận cùng nhóm, giữ các bản liên quan ngoài train và validation nếu một ảnh của nhóm đã được giữ cho test. Nếu cùng cảnh nhưng khác trạng thái hàng, ghi quan hệ nhóm để tránh rò rỉ. Đánh dấu các cặp còn mơ hồ để rà trước khi định split.
3. Lưu một lượt rà riêng dưới `data/working/label_review/<review_id>/`. `review_queue.csv` ghi ID, nguồn, split gốc, vấn đề, đường dẫn ảnh hoặc overlay và nhóm nếu có. `labeling_rules.md` ghi quy tắc cùng ví dụ đã thống nhất. `review_log.csv` ghi ID ảnh hoặc nhóm, quyết định, người xác nhận, ngày, lý do và bằng chứng. Khi sửa nhãn, lưu nhãn mới ngoài `data/raw` và dẫn đường dẫn từ nhật ký.
4. Mỗi ảnh được giữ lại cần có quyết định đã duyệt: giữ nhãn dương nếu box đúng và đủ, xác nhận âm tính nếu người rà xác nhận không có vùng trống thuộc phạm vi, hoặc sửa nhãn và kiểm lại overlay. Ảnh còn mơ hồ được cách ly khỏi phiên bản đang khóa. Mẫu rà giúp thống nhất quy tắc trước khi áp dụng rộng hơn. Nhãn chưa xem vẫn phải được ghi là chờ rà, kể cả khi quy tắc đã thống nhất từ mẫu.

| Đối tượng rà | Quyết định ghi vào `review_log.csv` |
|---|---|
| Ảnh | `keep_positive`, `confirm_negative`, `relabel`, `quarantine` |
| Nhóm ứng viên | `keep_one`, `group_together`, `distinct`, `quarantine` |
| Mục chưa có quyết định | `pending` cho đến khi có người xác nhận |

### Thao tác gán/sửa nhãn khi cần

Policenta đã có nhãn, nên bắt đầu bằng cách kiểm tra ảnh cùng nhãn có sẵn. Chỉ sửa những ảnh đã xác định có lỗi hoặc khác chính sách. `batch_001` của PS MART có 49 ảnh đang được rà. Gán nhãn box trước khi tính chỉ số trên ảnh dùng để đánh giá tại cửa hàng. [Quy tắc và ví dụ PS MART](../data/working/label_review/psmart_review_001/labeling_rules.md#ranh-giới-nhãn).

Một lựa chọn chạy trên máy là [Labelme](https://github.com/wkentaro/labelme), hỗ trợ hình chữ nhật và lưu annotation JSON. Theo tài liệu tại thời điểm lập kế hoạch, nhánh 7.x yêu cầu Python 3.12 trở lên; nếu giữ Python 3.11, Codex cần chọn bản tương thích thuộc nhánh 6.3.x, kiểm tra và khóa phiên bản. Chỉ cài khi thực sự đến bước sửa/gán nhãn.

1. Codex cài công cụ phù hợp trong môi trường trên D, đặt cấu hình/đầu ra trong dự án và kiểm tra mở GUI được. Dùng vẽ thủ công trước, chưa cần tính năng AI tự tải model phụ.
2. Mở bản làm việc trong `data/working`, không lưu đè nhãn trong `raw`. Nếu cần sửa nhãn YOLO có sẵn, Codex tạo bản JSON trung gian từ box để mở trong Labelme; giữ tên ảnh, class và tọa độ chính xác.
3. Chọn công cụ hình chữ nhật, khoanh vùng mục tiêu và đặt tên duy nhất `empty_space`. Một ảnh có nhiều vùng phải khoanh đầy đủ. Lưu ảnh âm tính trong manifest sau khi xem, không thêm một box giả để đánh dấu âm tính.
4. Lưu JSON gốc của công cụ. Codex chuyển rectangle JSON sang YOLO TXT bằng kích thước thật của ảnh; chỉ nhận những shape được hỗ trợ, không tự biến polygon tùy ý thành một nhãn mà chưa có quy tắc.
5. Mở overlay dựng từ **TXT sau chuyển đổi** để so lại ảnh. Kiểm tra vài box ở mép ảnh, ảnh dọc/ngang và ảnh không có box. Sửa lỗi chuyển đổi trước khi chạy trên cả bộ.
6. Ghi người rà soát, trạng thái và lý do thay đổi. Đóng băng bản đã duyệt cùng manifest; không trộn JSON chưa kiểm tra vào dataset chính thức.

## 6. Ảnh trùng, chia tập và tạo phiên bản public

Giữ split thực nhận của Policenta nếu audit xác nhận phù hợp. Với `policenta_reviewed_v1`, chọn các dòng `approved_positive` và `approved_negative` từ manifest nhãn làm việc. Ghi số lượng thực giữ lại và lý do bỏ các ảnh chưa đạt điều kiện.

Trước khi khóa bản mở rộng hoặc ghép nguồn, so ảnh trùng chính xác và ứng viên gần trùng giữa các ảnh thuộc phạm vi sử dụng và các tập test được bảo vệ, gồm cả các cặp cùng nguồn hoặc cùng split. Với bản gộp, đối chiếu toàn bộ ảnh của cả hai nguồn và mọi split. Dùng SHA-256 để tìm file giống hệt và perceptual hash để đưa cặp gần giống vào hàng đợi rà soát. Hai trạng thái hàng khác nhau trên cùng một kệ có thể rất giống về nền, nên người rà soát cần xem ảnh trước khi quyết định.

Gán `group_id` cho bản trùng và nhóm gần trùng đã xác nhận. Mỗi nhóm thuộc một split trong cùng phiên bản. Giữ ngoài train/validation mọi ảnh test, các ảnh cùng nhóm và các ứng viên chung nhóm test chưa phân giải. Xét quan hệ nhóm theo cả hai chiều, kể cả khi FYP có bản sao. Ghi quyết định giữ, loại hoặc cách ly. Nếu cần tổ chức lại split cho phiên bản mới, ghi là split riêng của dự án và giữ `source_split`. Báo riêng số ảnh thô, số ảnh giữ lại và số nhóm độc lập khi có đủ bằng chứng. Tổng số ảnh từ hai nguồn không đủ để suy ra số mẫu độc lập.

Manifest tối thiểu cần các cột:

```text
image_id, source, source_version, original_filename, sha256,
group_id, source_split, split, label_status, width, height
```

Các giá trị `label_status` có thể là `unlabeled`, `reviewed_positive`, `reviewed_negative`, `needs_review`, `excluded`. `unlabeled` dùng cho ảnh chưa gán nhãn và giữ `box_count` trống. Không đưa các dòng chưa gán nhãn hoặc đang chờ rà soát vào train.

Khóa dataset tạo bản dẫn xuất từ các quyết định đã duyệt và lưu danh sách ảnh từng tập, nhãn, ánh xạ lớp, phiên bản quy tắc và hash của manifest. Trước khi khóa, đối chiếu đường dẫn ảnh và nhãn, số box hợp lệ, nhãn âm tính và nhóm chéo split. Giữ raw để truy ngược từng dòng manifest. [Prompt 3B](CODEX_PROMPTS.md#prompt-3b)

Với `policenta_reviewed_v1`, lấy đúng danh sách test và nguyên byte ảnh, nhãn từ `public_v0`. Kiểm tra SHA-256 của ảnh và nhãn, ghi hash manifest và tệp khóa nguồn trong bản mới, đồng thời giữ test riêng khi phát triển. [Tệp khóa `public_v0`](../data/processed/public_v0/lock.json)

Sau khi khóa dataset, dùng từng split theo mục đích sau.

- Train dùng để học; validation chọn cấu hình/checkpoint/ngưỡng.
- Test giữ riêng để đánh giá cuối, không dùng chọn tham số.
- Augmentation chỉ áp dụng trên train, sau khi chia tập.
- SSDLite320–MobileNetV3 Large (B1), YOLO11n (E1) và YOLO11s (E2) dùng cùng phiên bản dữ liệu đã khóa và cùng danh sách train, validation, test cho lượt so sánh chính.
- `public_v0` đã khóa thì giữ nguyên. Mọi thay đổi thuộc phiên bản mới.

**Ảnh demo ngẫu nhiên và tập kiểm thử có hai mục đích riêng.** Ảnh demo có thể là ảnh chụp hoặc tải lên ngay lúc sử dụng, kể cả ảnh kệ chưa thấy trong train và validation. Dùng các ảnh này để quan sát từng trường hợp. Muốn báo chỉ số so sánh, dùng danh sách ảnh có nhãn đã khóa và giữ độc lập theo nhóm. Nếu báo điểm trên một mẫu ngẫu nhiên từ tập đã giữ riêng, ghi tập nguồn, cách lấy mẫu, seed và ID ảnh, rồi dùng đúng mẫu đó cho cả ba mô hình. Giữ kết quả công khai và PS MART riêng, không chỉnh mô hình hoặc ngưỡng dựa trên ảnh test.

`public_v1` dùng chung một lớp `empty_space` và cấu trúc `images/{train,val,test}` cùng `labels/{train,val,test}`. Train gồm 682 ảnh Policenta và 67 ảnh FYP. Validation gồm 197 ảnh Policenta và 17 ảnh FYP. Khi chia tập gộp, 279 ảnh được giữ trong `held/` theo nhóm có liên hệ với test và một bản sao được loại khỏi danh sách train và validation. Các ảnh giữ kích thước gốc của bản xuất, 416 × 416 cho Policenta và 640 × 640 cho FYP. [Dataset card public_v1](../data/processed/public_v1/dataset_card.md)

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.build_public_v1 --verify
```

## 7. Khi chưa đủ nhóm PS MART để huấn luyện

Dùng `public_v0` cho lượt chạy thử đọc ảnh, loss, lưu checkpoint và xuất dự đoán. Lượt so sánh chính cần pipeline đã kiểm chứng và phiên bản public đã khóa dùng chung cho cả ba detector.

Trong thời gian đó có thể làm API nhận ảnh, giao diện tải ảnh mới, xem khung phát hiện và cho người dùng xác nhận hoặc đánh dấu báo nhầm. Người dùng có thể chọn một vùng kệ ngay trên ảnh để lọc các khung hiển thị sau suy luận. Dữ liệu minh họa giao diện cần ghi rõ là minh họa.

Đợt `batch_001` có 49 ảnh. Cần xác nhận buổi chụp, số nhóm độc lập và mức đa dạng trước khi chọn cách đánh giá. Nếu dữ liệu tại cửa hàng còn ít, báo kết quả kiểm tra tại chỗ theo phạm vi thực tế và tiếp tục dùng dữ liệu công khai cho baseline.

## 8. Kiểm kê PS MART và chọn cách dùng

Đã kiểm kê 49 ảnh trong `batch_001`. Chưa biết tổng số ảnh sẽ thu thập, số buổi chụp và số kệ. Ghi số lượng thực tế, số buổi chụp, số kệ và độ đa dạng về trạng thái kệ, góc chụp, ánh sáng hoặc vật che. Giữ ảnh gốc trong `data/raw/psmart/`.

Xem [manifest batch_001](../data/manifests/psmart_batch_001.csv) và [báo cáo kèm contact sheet](../outputs/audits/psmart_batch_001_20261204T234709+0700_11ac47/report.md). `import_batch` ghi đợt nhập và `review_id` tra theo contact sheet. Mã kệ, buổi chụp, nhóm và split để trống đến khi có xác nhận. Khi cần kiểm kê lại, chạy `& '.\scripts\project-python.ps1' -m src.psmart.inventory_psmart batch_001` trong PowerShell. Lượt mới tạo báo cáo và manifest có tên riêng nếu đã có manifest của batch.

Ghi metadata: mã kệ, buổi chụp, ngày, video nguồn nếu có, góc chụp, nhóm ảnh và phiên bản bố trí. Nếu tạo tình huống bằng cách lấy bớt sản phẩm, ghi đó là tình huống dàn dựng; tập đánh giá nên có thêm trạng thái vận hành tự nhiên.

Các detector học, đánh giá và dự đoán trên ảnh chụp đã thống nhất hướng nhưng **chưa nắn phối cảnh**, với preprocessing của từng mô hình. Nhãn box phải khớp đúng hướng và kích thước ảnh đã lưu. Khi ánh xạ sang planogram, phần mềm biến đổi bốn góc box sang mặt kệ tham chiếu. Chỉ dùng crop căn chỉnh cho bài toán theo slot nếu có dữ liệu phù hợp. Giữ quy ước ảnh đầu vào nhất quán đến bước demo.

Chờ kiểm kê các thông tin trên và xác nhận mức độc lập giữa các nhóm trước khi quyết định chia tập hoặc dùng ảnh PS MART để train. Rà trùng và gần trùng trong bộ ảnh mới và đối chiếu với dữ liệu công khai trước khi chốt cách dùng. Nếu quá ít ảnh hoặc buổi chụp, ưu tiên giữ ảnh mới thành tập kiểm tra riêng sau khi xác nhận nhãn, giữ ngoài train/validation và báo mức độ bao phủ thực tế.

Nếu sau đó có đủ nhóm độc lập và nhãn đã duyệt, mới cân nhắc chia train/validation/test theo **buổi chụp, video hoặc nhóm gần trùng**, trước khi tăng cường dữ liệu. Giữ các khung hình liên tiếp cùng nhóm. Nhãn slot và ảnh detection giữ cùng split.

Để kiểm tra khả năng xử lý ảnh mới, ghi phạm vi tập test theo kệ, buổi chụp và nguồn ảnh nếu có metadata. Nếu cùng một kệ xuất hiện ở train và test trong các buổi độc lập, kết quả chỉ cho biết khả năng xử lý lần chụp mới của kệ đó. Kết luận về kệ hoặc cửa hàng khác cần ảnh kiểm thử riêng phù hợp.

Nếu đủ điều kiện tạo `mixed_v1`, lấy từ một phiên bản public đã khóa và giữ các tập thành phần:

| Tập | Cách sử dụng |
|---|---|
| `public_train` + `psmart_train` | Train hỗn hợp |
| `public_val` | Theo dõi khả năng trên nguồn công khai |
| `psmart_val` | Chọn cấu hình phục vụ môi trường PS MART |
| `public_test` | Đánh giá cuối trên nguồn công khai |
| `psmart_test` | Đánh giá cuối tại cửa hàng |

Báo cáo public và PS MART riêng. Không chỉ gộp tất cả thành một điểm vì phần public lớn có thể che kết quả kém tại cửa hàng. Ngưỡng cảnh báo phải được chọn trên validation trước khi xem kết quả test.

Không lấy ảnh test đã xem lỗi đưa trở lại train trong cùng thực nghiệm. Muốn cải thiện, thu thập dữ liệu mới từ tình huống tương tự và quản lý vòng thử nghiệm tiếp theo riêng.

## 9. Đánh giá box và đánh giá theo vị trí trưng bày

Luồng phát hiện vùng trống trên ảnh mới dùng nhãn box để đánh giá. Chỉ luồng nêu tên hàng dự kiến mới cần **planogram** với mã kệ, ảnh tham chiếu, vùng từng vị trí, mã/tên SKU, phiên bản và thời điểm hiệu lực. Sơ đồ được thiết lập độc lập với dự đoán của mô hình và cập nhật khi đổi vị trí hàng.

Để đánh giá cảnh báo theo vị trí đã đăng ký, cần nhãn thủ công cho từng vị trí trên ảnh với ba trạng thái có dấu hiệu trống, chưa thấy vùng trống và không đủ khả năng quan sát. Người gán nhãn xác nhận độc lập và giữ kết quả mô hình riêng với nhãn chuẩn.

Box đánh giá khả năng định vị khoảng trống. Nhãn theo vị trí đánh giá hệ thống có cảnh báo đúng nơi và gắn đúng tên hàng dự kiến hay không. Một vị trí trống không chứng minh SKU đã hết trên toàn kệ hay trong kho.

HOG + SVM là phương án bổ sung ở mức slot khi có ảnh ô kệ cùng nhãn phù hợp. Baseline phát hiện box của dự án là SSDLite320–MobileNetV3 Large. Policenta không tự cung cấp các slot hay planogram của PS MART.

Crop slot phải lưu `parent_image_id`, `group_id`, `slot_id`, `split` và kế thừa split của ảnh nguồn; không random split lại các crop. Train của SVM phải có cả hai trạng thái có gap và chưa thấy gap được xác nhận. Chỉ fit scaler/đặc trưng có học và classifier trên train, chọn tham số bằng validation.

Trong đánh giá, tách nhãn thật `not_observable` khỏi dự đoán unknown. Trên slot thật sự quan sát được, trường hợp có gap nhưng hệ thống trả unknown được tính là chưa cảnh báo đúng trong Recall. Báo coverage và số trường hợp không đủ quan sát, không loại toàn bộ dự đoán khó trước khi tính F1.

## 10. Thí nghiệm tối thiểu và điều kiện hoàn thành

**Baseline là SSDLite320–MobileNetV3 Large (B1)** của Torchvision. **YOLO11n (E1)** và **YOLO11s (E2)** là hai cấu hình đối chiếu trong cùng họ YOLO11. Cả ba được tinh chỉnh cho một lớp `empty_space` trên cùng phiên bản đã khóa của bộ `policenta_approved` và dùng cùng danh sách train, validation, test. Chỉ cân nhắc `mixed_v1` khi dữ liệu PS MART đủ điều kiện. Báo kết quả PS MART riêng. [Bộ Policenta đã chốt nhãn](../data/processed/policenta_approved/README.md)

Giữ nhãn chuẩn trong dataset dùng chung. Adapter của SSDLite chuyển tọa độ YOLO chuẩn hóa sang `xyxy` pixel ảnh gốc và ánh xạ lớp `empty_space` sang ID foreground 1. Dự đoán của cả ba được quy về ảnh gốc đã thống nhất hướng trước khi tính mAP50, mAP50:95, Precision, Recall và F1 theo cùng quy tắc ghép box. Chọn checkpoint và ngưỡng bằng validation rồi khóa trước final test. Chỉ đo Precision, Recall và F1 theo slot khi có nhãn slot phù hợp.

Ghi độ phân giải 320 × 320 của SSDLite và `imgsz` thực dùng của YOLO. Kết quả phản ánh toàn bộ cấu hình đã chạy, kể cả khác biệt về độ phân giải và tiền xử lý. Khi đo thời gian, dùng cùng phần cứng, precision, batch 1, warm-up và phạm vi đo. Công bố số đo mô hình và toàn ứng dụng riêng. [Tài liệu SSDLite của Torchvision](https://docs.pytorch.org/vision/stable/models/ssdlite.html).

### Trạng thái chuẩn bị dữ liệu

Theo dõi trạng thái đã làm và bằng chứng trong [PROJECT_STATUS.md](PROJECT_STATUS.md). Dùng [Prompt 3A](CODEX_PROMPTS.md#prompt-3a) để chuẩn bị lượt rà, [Prompt 3B](CODEX_PROMPTS.md#prompt-3b) khi quyết định rà đã đủ cho bản public, và [Prompt 5](CODEX_PROMPTS.md#prompt-5) cho bộ ảnh PS MART. Hồ sơ nguồn FYP và nguồn nhãn từng ảnh có trong [bản FYP đã chốt](../data/processed/fyp_approved/v001/dataset_card.md) và [bản gộp public_v1](../data/processed/public_v1/dataset_card.md).

### Gate cho phép train chính thức

Phiên bản dùng train cần có ánh xạ lớp và độ đầy đủ nhãn đã duyệt, nhãn âm tính đã xác nhận, lỗi file/box đã xử lý, kết quả rà trùng trong phạm vi các nguồn/split được dùng, split manifest và YAML đúng đường dẫn D. Người dùng rà overlay trước khi chốt dataset. Giai đoạn hiện tại chỉ chuẩn bị kế hoạch và dữ liệu.

## Nguồn tham khảo

- [Policenta: trang tổng quan, lớp nhãn và giấy phép](https://universe.roboflow.com/policenta/empty-shelf-detection).
- [Policenta v15: số ảnh, split, preprocessing và augmentation](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15).
- [FYP v4: nguồn ứng viên để audit](https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4).
- [Roboflow: tải Universe dataset về ZIP](https://docs.roboflow.com/universe/download-a-universe-dataset).
- [Ultralytics: định dạng dữ liệu object detection](https://docs.ultralytics.com/datasets/detect/).
- [Labelme: công cụ gán nhãn, định dạng JSON và phiên bản Python hỗ trợ](https://github.com/wkentaro/labelme).

Các mốc ngày, quy tắc audit, split và cách đánh giá theo vị trí trong tài liệu này là phương án tổ chức thực nghiệm đề xuất cho dự án; không phải yêu cầu do tác giả Policenta hoặc giảng viên đã xác nhận.
