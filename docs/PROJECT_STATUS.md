# Tiến độ thực tế của PS MART Shelf AI

## Đã triển khai Policenta V3 ngày 13/12/2026

| Bước | Bằng chứng và kết quả |
|---|---|
| 1 | [Kiểm kê và kiểm thử ban đầu](../outputs/audits/policenta_v3_start_20261213_01/). Dữ liệu và trọng số đặt trong workspace trên D. |
| 2–3 | [Đối chiếu nhãn](POLICENTA_V3_DATA.md). Đủ 1.045 ảnh, 7.057 Void gốc, 0 Void thêm. Đã khóa một phiên bản G1–G3. |
| 4 | [Smoke và pilot bốn mô hình](POLICENTA_V3_RUNBOOK.md). [87 kiểm thử Python đạt](../outputs/audits/policenta_v3_start_20261213_01/tests_release.log), kiểm tra cú pháp 6 tệp JavaScript của web và kịch bản trình duyệt đạt. |
| 5 | [A–D và lượt riêng 960 px](POLICENTA_V3_TRIALS.md). Chọn D theo mAP50–95 validation. |
| 6 | [Bốn checkpoint từ pretrained, seed 42](../outputs/experiments/policenta_v3_01/pretest_seal.json). YOLO11n được chọn trước test. |
| 7 | [Điểm trên 106/112 ảnh, phân tích và tốc độ](POLICENTA_V3_RESULTS.md). Mỗi mô hình được chấm test một lần. |
| 8–9 | [Web V3 và kịch bản](WEB_DEMO.md), [API](../outputs/audits/web_v3_api_u980zkkt/checks.json), [Chrome cổng chính](../outputs/web_demo/policenta_v3/20261212232514028-flows/flows.json). Đã kiểm tra đường chạy V2 ở cổng riêng và đối chiếu [5.345 tệp](../outputs/audits/policenta_v3_start_20261213_01/v2_evidence_sha256.json) trước và sau khi chuyển máy chủ. |

Vẫn còn rủi ro ở G2, ô hẹp, độ nhất quán khi gắn nhãn và khả năng khái quát. Mới có một seed, nhãn do AI rà, chưa kiểm thử điện thoại thật hoặc cửa hàng thật. Chưa có bằng chứng suy ra tồn kho, số lượng, tên SKU hay hiệu quả tại PS MART từ V3. Không hiệu chỉnh tiếp trên test đã dùng.

[Dữ liệu và cách gắn nhãn](POLICENTA_V3_DATA.md) · [Thử nghiệm A–D](POLICENTA_V3_TRIALS.md) · [Bảng điểm và phân tích lỗi](POLICENTA_V3_RESULTS.md) · [Lệnh tái kiểm tra](POLICENTA_V3_RUNBOOK.md)

---

## Hồ sơ lịch sử V2 và các phiên bản trước

Các mô tả và số đo từ đây trở xuống phản ánh trạng thái tại thời điểm ghi nhận. Dùng hướng dẫn V3 ở đầu trang cho phiên bản hiện tại.

**13/12/2026 · Giao diện trình diễn.** Đã triển khai ba màn hình, liên kết khung với ảnh cắt, đối chiếu cùng tọa độ, nhãn tham chiếu từ Void và bảng số liệu tương tác. Đã chạy bốn checkpoint thật và thử trên Chrome từ 320 đến 1.440 px. Chưa thử camera điện thoại thật. [Hướng dẫn và bằng chứng](WEB_DEMO.md) · [Phạm vi công việc](PROMPT_WEB_SHELF_AI.md)

**13/12/2026 · Bốn mô hình trên Policenta G1–G5.** YOLO26n chạy 22 epoch, chọn epoch 10, F1 test 39,39%, mAP50–95 test 8,50%. Web giữ YOLO11n mặc định và cho chọn YOLO26n, so sánh bốn mô hình trên một ảnh hoặc mở sáu biểu đồ. Các lần so sánh tính theo khung dự đoán, một vị trí có thể có nhiều khung. [Sổ thực nghiệm](EXPERIMENTS.md#so-sánh-chính-thức-trên-policenta-g1g5) · [Kết quả web](WEB_DEMO.md) · [Yêu cầu giao diện đã triển khai](PROMPT_WEB_SHELF_AI.md)

## Các mốc trước đó

**Đã thêm chế độ đối chiếu ba mô hình trên cùng ảnh.** Website chạy lần lượt SSDLite320, YOLO11n và YOLO11s, hiển thị khung và số vùng G1–G5, ngưỡng đã chọn trên validation và thời gian theo lượt. Đã thử lọc đồng thời ba khung, trường hợp một mô hình lỗi và chuyển sang ảnh khác trên Chrome. [Ảnh giao diện](../outputs/web_demo/policenta_g1_g5_20261212_photo_comparison/desktop-photo-comparison.png)

**Đã mở rộng thư viện mẫu lên 197 ảnh validation Policenta.** Website chia 17 trang, có tìm kiếm theo mã ảnh và giữ sáu ảnh chọn lọc ở đầu danh sách. Ảnh được chọn chạy bằng mô hình hiện tại. Đã kiểm tra đủ 197 mã và dùng Chrome thử chuyển trang, tìm ảnh và nhận diện trên bố cục desktop và màn hình hẹp. [Ảnh giao diện](../outputs/web_demo/policenta_g1_g5_20261212_sample_catalog/mobile-sample-gallery.png)

**Website đã hỗ trợ chọn ba mô hình nhận diện.** Có thể chạy cùng ảnh qua SSDLite320, YOLO11n và YOLO11s bằng checkpoint và ngưỡng validation riêng. Đã thử tải ảnh và chuyển qua cả ba mô hình trên Chrome. [Hướng dẫn](WEB_DEMO.md) · [Ảnh kiểm thử SSDLite320](../outputs/web_demo/policenta_g1_g5_20261212_model_choice/mobile-model-ssdlite.png)

**Đã mở rộng bộ lọc và biểu đồ trên website.** Có thể lọc từng nhóm G1–G5, lọc trạng thái xác nhận G1 và sắp theo độ tin cậy, nhóm hoặc vị trí. Website hiển thị sáu biểu đồ từ ba mô hình đã đo. Đã kiểm tra luồng trên Chrome từ 320 đến 1440 px, gồm bố cục ngang. [Hướng dẫn và ảnh minh họa](WEB_DEMO.md) · [Bộ biểu đồ PDF](../deliverables/baseline_report.pdf)

**Đã triển khai web kiểm tra ảnh kệ với YOLO11n.** Website cho tải ảnh, hiển thị khung G1–G5 và xác nhận hoặc đánh dấu báo nhầm cho G1. Đã thử trên Chrome ở chiều rộng 1440 px và 390 px, gồm suy luận ảnh mẫu, tải tệp, cập nhật số G1, hiển thị lỗi ảnh và xem biểu đồ. Chưa thử trên điện thoại thật. [Hướng dẫn chạy](WEB_DEMO.md) · [Ảnh kiểm thử desktop](../outputs/web_demo/policenta_g1_g5_20261212/desktop-inspection.png) · [Ảnh kiểm thử di động](../outputs/web_demo/policenta_g1_g5_20261212/mobile-inspection.png)

**Đã train, chấm test và đo thời gian xử lý ba mô hình trên Policenta G1–G5.** SSDLite320, YOLO11n và YOLO11s lần lượt chạy 19, 21 và 23 epoch. Cả ba được chấm với checkpoint và ngưỡng khóa từ validation. YOLO11n có F1 cao nhất trên test, YOLO11s có mAP50–95 cao nhất trên test. Ba mô hình được đo thời gian trên cùng 40 ảnh validation. [Sổ thực nghiệm](EXPERIMENTS.md#so-sánh-chính-thức-trên-policenta-g1g5) · [Biểu đồ](../deliverables/baseline_comparison.pdf)

**Pipeline năm lớp đã qua chạy thử trên GPU.** SSDLite320, YOLO11n và YOLO11s đã hoàn thành một epoch trên 12 ảnh train và 12 ảnh validation, lưu và nạp lại checkpoint rồi chấm bằng bộ đánh giá chung. Với batch 1, cả ba bỏ đúng bước cập nhật trên ảnh được đánh dấu bỏ qua toàn ảnh. [Bằng chứng smoke năm lớp](../outputs/train/prompt6a_policenta_void_g1_g5_v2_smoke_20261211T235037Z_87ns61hk/validation_results.json)

**Đã khóa Policenta `policenta_void_g1_g5_v2`.** Đã rà lại 1.364 khung thuộc G6 cũ theo đúng Void nguồn. Có 593 khung chuyển được sang G1–G5, 303 khung sai và 468 vùng chưa đủ căn cứ được đánh dấu bỏ qua. Bộ giữ đủ 1.045 ảnh, gồm 991 ảnh trong split chính và 54 ảnh đối chiếu. [Hồ sơ bản năm lớp](../data/processed/policenta_void_g1_g5_v2/dataset_card.md) · [Xem nhãn trên ảnh](../data/processed/policenta_void_g1_g5_v2/tra_cuu.html)

**Đã khóa `policenta_void_approved_v1` theo xác nhận chốt cả split chính.** Bộ dùng 991 ảnh Policenta, gồm 682 ảnh train, 197 validation và 112 test. Có 1.838 khung G1, truy được về từng dòng Void nguồn. 54 ảnh liên quan tới test nằm riêng trong bộ đối chiếu bổ sung. [Hồ sơ bộ đã chốt](../data/processed/policenta_void_approved_v1/dataset_card.md)

**Đã đóng gói toàn bộ 1.045 ảnh Policenta v15 thành `policenta_void_full_v1`.** Bộ có 682 ảnh train, 197 validation, 112 test và 54 ảnh kiểm tra bổ sung cùng nhóm test. Ảnh có nhãn một phần lưu vùng dương, nền theo vùng và vùng bỏ qua. [Bộ đầy đủ](../data/processed/policenta_void_full_v1/dataset_card.md)

**Đã chốt bản `policenta_void_chot_v1` chỉ dùng Policenta v15.** Đã ghi quyết định cho 1.045 ảnh và toàn bộ 7.057 khung nguồn. Bản khóa chứa 236 ảnh với 463 khung G1 truy được tới `Void` gốc. Các lượt train và so sánh trước vẫn thuộc `public_v5`. [Hồ sơ bản khóa](../data/processed/policenta_void_chot_v1/dataset_card.md) · [Báo cáo rà Policenta](POLICENTA_RECHECK.md)

**Đã chuẩn bị đối chứng sửa nhãn trên ảnh công khai.** Lô rà có 120 ảnh validation, 160 ảnh train và 54 ảnh dự phòng. Đã chấm mốc nhãn cũ trên hai phần validation. Lượt chấm trước/sau và train A/B chờ xuất quyết định rà nhãn. [Cách mở gói và chạy đối chứng](PUBLIC_GAP_EXPERIMENT.md)

**Rà tiến độ trước khi triển khai demo ngày 12/12/2026.** Đã chạy lại `public_v5 preflight` đạt và đối chiếu lượt tăng cường từ dự đoán validation đã lưu. [Bản đánh giá tiến độ lúc đó](PROGRESS_REVIEW_20261212.md)

**YOLO11n tăng cường ảnh đã chạy xong.** Run `prompt6a_public_v5_yolo11n-light_20261211T113446Z_t05i9exd` hoàn tất 31 epoch, checkpoint tốt nhất ở epoch 19. Trên 398 ảnh validation, mAP50–95 đạt 20,29%, F1 49,78%; chưa có kết quả test hoặc phép đo latency riêng cho run mới. Trạng thái trước đây ghi đang chờ chạy đã lỗi thời. [Kết quả và cách tái lập](EXPERIMENTS.md#đối-chiếu-tăng-cường-ảnh-cho-yolo11n)

**Ngày 11/12/2026 đã hoàn tất so sánh ba mô hình của Prompt 6A trên `public_v5`.** SSDLite, YOLO11n và YOLO11s lần lượt chạy 20, 26 và 26 epoch. Cả ba đã được chấm trên cùng 181 tệp test với checkpoint và ngưỡng khóa từ validation. Đã đo tốc độ trên cùng 40 ảnh validation. Sổ thực nghiệm có bảng huấn luyện, điểm validation và test, số báo nhầm và tốc độ xử lý. [Các bảng thống kê](EXPERIMENTS.md#so-sánh-chính-thức-prompt-6a-trên-public_v5) · [Kết quả test](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/test/results.json) · [Số đo tốc độ](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/latency_wf89f7rn/results.json)

**Ngày 11/12/2026 đã khóa `public_v5` sau khi người dùng duyệt 51 ảnh âm tính Retail.** Gói gồm 1.923 cặp ảnh–nhãn, chia 1.344 train, 398 validation và 181 test. Theo nguồn có 991 Policenta, 134 FYP và 798 Retail. Lô mới giữ split nguồn với 35 train, 10 validation và 6 test. Đã kiểm tra đủ cặp ảnh–nhãn, đối chiếu SHA-256 của toàn bộ 1.872 cặp kế thừa và chạy bước kiểm tra của trình so sánh ba mô hình. [Hồ sơ bộ dữ liệu](../data/processed/public_v5/dataset_card.md) · [Manifest](../data/processed/public_v5/manifest.csv) · [Danh sách 51 ảnh](../data/processed/public_v5/negative_additions.csv)

**Ngày 11/12/2026 đã audit Retail Shelf Object Detection v2.** ZIP và bản giải nén khớp 2.299 tệp. Có 1.148 cặp ảnh–nhãn, gồm 960 ảnh có nhãn `empty` và 188 ảnh chỉ có `object`. Lớp `empty` có 5.025 khung và 266 đa giác. Đã xem 28 ảnh mẫu. Đối chiếu phát hiện 11 ảnh train/validation nguồn khớp ảnh test hiện tại và 80 ảnh test nguồn khớp hoặc nghi liên quan train/validation của dự án. Retail v2 đang là nguồn ứng viên để chọn theo nhóm cảnh và rà lại nhãn. [Báo cáo](../outputs/audits/retail_shelf_v2_20261210T201707Z_ad983fa5/assessment.md) · [Hồ sơ nguồn](../data/provenance/retail_shelf_v2.source.json)

**Kiểm đếm lại Retail v2.** Xác nhận 185 ảnh cùng ảnh gốc với Policenta/FYP, tương đương 16,1%. Tính cả 43 ảnh có bằng chứng cùng cảnh hoặc chung mảnh ảnh, tổng là 228 ảnh, tương đương 19,9%. Có 19 ảnh Retail train/validation liên quan test đã khóa và 81 ảnh Retail test liên quan train/validation hiện tại. [Báo cáo đối chiếu lại](../outputs/audits/retail_shelf_v2_recheck_20261211/whole_frame_check.md)

**Đã lọc 898 ảnh Retail v2 để rà nhãn.** Để ngoài đợt này 228 ảnh trùng hoặc chung cảnh với Policenta/FYP, 3 ảnh nối với các nhóm đó qua ảnh Retail khác, 17 ảnh có đại diện cùng nhóm trong Retail và 2 ảnh còn nghi vấn. Đã xác minh bản sao ảnh và nhãn khớp SHA-256 với tệp nguồn. Trong số ảnh giữ lại, 752 ảnh có nhãn vùng trống nguồn và 146 ảnh chỉ có nhãn sản phẩm. Các ảnh vẫn mang thông tin split nguồn, chưa được chia tập cho dự án. [Manifest](../data/manifests/retail_v2_dedup_001.csv) · [Nhật ký lọc](../outputs/audits/retail_shelf_v2_recheck_20261211/dedup_selection/selection_log.csv)

**Đã đánh số và tạo nhãn làm việc cho Retail v2.** Có 898 ảnh mang mã RT001–RT898 và 4.166 vùng trống từ nhãn nguồn được đưa vào danh mục. Đã rà trực quan 40 ảnh với 124 quyết định theo quy tắc sáu nhóm, gồm 30 khung Trống thật nháp trên 14 ảnh. Các vùng đề xuất tự động được đánh dấu bằng dấu hỏi. [Danh mục và bảng ảnh](../data/working/label_review/retail_v2_review_001/README.md) · [Ảnh mẫu](../data/working/label_review/retail_v2_review_001/mau_nhan_da_danh_so.jpg)

**Đã đóng gói dữ liệu tổng `public_v2`.** 2.302 tệp ảnh gồm 749 train, 214 validation, 162 test, 279 giữ theo nhóm cảnh và 898 Retail v2 ở phần rà nhãn. 162 ảnh test đã bao gồm 20 ảnh test của `public_v1`. Retail nằm trong `retail_review/` cùng nhãn gốc, nhãn nháp và ảnh đánh số. Tệp khóa ghi SHA-256 của các thành phần trong gói. [Hồ sơ bản tổng](../data/processed/public_v2/dataset_card.md) · [Danh mục toàn bộ](../data/processed/public_v2/collection.csv)

**Đã chốt Retail v2 theo lô trong `public_v3`.** Có quyết định cho đủ 898 ảnh. Đưa 38 ảnh vào train và 20 ảnh vào validation, với 96 khung nhóm 1. Số lượng sau khi gộp là 787 train, 234 validation và 162 test. Giữ riêng 684 ảnh có vùng nhóm 4–6, 132 ảnh chưa có nhãn nhóm 1 phù hợp và 24 ảnh thuộc test nguồn Retail. Tập test trong bản tổng dùng các cặp ảnh và nhãn của `public_test/v001`. [Hồ sơ bản chốt](../data/processed/public_v3/dataset_card.md) · [Sổ quyết định Retail](../data/processed/public_v3/retail/README.md)

**Đã ghép Policenta, FYP và Retail thành bộ dùng trực tiếp `public_v4`.** Có 1.309 train, 388 validation và 175 test, với 747 ảnh Retail đủ nhãn. Test gồm 162 cặp đã khóa và 13 cặp Retail test nguồn. Các quyết định rà trực quan được ưu tiên. Các khung nguồn Retail được dùng theo lệnh chốt theo lô. Có 151 ảnh Retail thiếu nhãn vùng trống phù hợp được ghi trong sổ quyết định. [Hồ sơ bộ chung](../data/processed/public_v4/dataset_card.md) · [Cấu hình YOLO](../data/processed/public_v4/data.yaml) · [Sổ quyết định](../data/processed/public_v4/retail_decisions.csv)

**Đã loại 7 ảnh khỏi danh sách rà Retail theo yêu cầu người dùng.** Tập xem có 144 ảnh chỉ có nhãn sản phẩm, giữ mã RT và chia thành 8 bảng ảnh. Danh mục ghi tập nguồn, tên tệp, đường dẫn gốc và SHA-256. [Mục lục 144 ảnh](../data/working/label_review/retail_v2_object_only_001/README.md) · [Quyết định loại 7 ảnh](../data/manifests/retail_v2.excluded_007.json)

**Đã rà lô ảnh chỉ có nhãn sản phẩm của Retail.** Đã xem đủ 11 ảnh test nguồn và lập lô 51 ảnh âm tính để xác nhận. Hai ảnh RT033 và RT191 có khung Trống thật nháp và nằm ngoài lô 51 ảnh. [Các bảng ảnh và quyết định](../data/working/label_review/retail_v2_negative_review_001/README.md)

**Ngày 11/12/2026 đã khóa `public_test/v001` theo xác nhận của người dùng.** Gói có đủ 112 ảnh test nguồn Policenta và 50 FYP, gồm 22 bản nhãn đã duyệt trước đó và 140 nhãn nguồn được chốt theo lô. Có 1.094 khung và 2 ảnh âm tính đã xác nhận. Giữ đủ 162 tệp, gồm 10 bản trùng byte, để chấm theo phạm vi đã chốt. Báo thêm kết quả trên 152 ảnh đại diện SHA-256. So SHA-256, pHash và các liên kết có sẵn với train/validation của `public_v1` chưa phát hiện trường hợp giao tập. Tập này đã sẵn sàng cho bước đánh giá sau huấn luyện chính thức. [Hồ sơ tập test](../data/processed/public_test/v001/dataset_card.md) · [Manifest](../data/processed/public_test/v001/manifest.csv)

Cập nhật 10/12/2026 theo múi giờ Asia/Saigon. Bản audit đã đối chiếu mục 6 của [bản bàn giao](CODEX_HANDOFF.md) với dữ liệu và môi trường tại máy. Trang này ghi trạng thái thực tế. Phạm vi và thứ tự triển khai nằm trong [MASTER_PLAN.md](MASTER_PLAN.md).

**Đã chạy thử Prompt 6A trên `public_v1`.** SSDLite320–MobileNetV3 Large, YOLO11n và YOLO11s hoàn tất một epoch mỗi mô hình trên RTX 4060. Đã xác minh hash của dữ liệu và ba checkpoint, nạp lại checkpoint và chấm lại dự đoán trên toàn bộ 214 ảnh validation. [Sổ thực nghiệm](EXPERIMENTS.md#chạy-thử-prompt-6a-trên-bản-gộp-public_v1) · [Kết quả validation](../outputs/train/prompt6a_public_v1_pilot_20261210T024237Z_1uxbn77_/validation_results.json)

**Đã khóa bộ gộp `public_v1`.** Các gói đầu vào là Policenta `v002` và FYP `v001`. Bản gộp có 749 train (682 Policenta, 67 FYP), 214 validation (197 Policenta, 17 FYP) và 20 test kế thừa từ `public_v0`. Rà khớp toàn ảnh và mảnh ghép dẫn tới 279 ảnh giữ riêng vì có liên kết ứng viên với test, gồm 271 FYP và 8 Policenta. Gói lưu đủ các ảnh và nhãn này trong `held/`. Một biến thể cùng ảnh được ghi trong bảng chia tập để dùng ảnh đại diện. [Dataset card](../data/processed/public_v1/dataset_card.md) · [Bảng chia tập](../data/processed/public_v1/split_plan.csv) · [Audit khớp cảnh](../data/manifests/public_v1.scene_audit.json)

**Đã khóa `policenta_approved/v002` theo xác nhận của người dùng cho đủ 930 ảnh.** Gói có 684 train, 203 validation, 43 ảnh giữ riêng vì có liên hệ đã biết hoặc nghi cùng cảnh với test, và 20 ảnh test kế thừa từ `public_v0`. Có 10 ảnh train nguồn chuyển sang validation để giữ các ảnh cùng nhóm trong một tập. Cột `label_origin` phân biệt nhãn đã duyệt từng ảnh, nhãn làm việc, ảnh âm được chốt theo lô và nhãn `Void` nguồn. Đây là bản Policenta riêng dùng để xây dựng `public_v1`. [Bộ Policenta đã chốt](../data/processed/policenta_approved/README.md) · [Dataset card v002](../data/processed/policenta_approved/v002/dataset_card.md)

**Bản `policenta_approved/v001` trước xác nhận theo lô.** Gói gồm 266 ảnh đã duyệt từng ảnh, trong đó 188 train, 65 validation và 13 giữ riêng. Bản có cùng 20 ảnh test kế thừa. [Dataset card v001](../data/processed/policenta_approved/v001/dataset_card.md)

**Rà nhãn làm việc trước xác nhận theo lô.** Tại `train_val_annotations_003`, 266 ảnh có nhãn toàn ảnh. Trong lượt rà 202 ảnh đã duyệt thêm 54 ảnh dương. 664 ảnh khi đó có nhãn làm việc hoặc quyết định khác đang chờ. Kiểm tra gần trùng đánh dấu 43 ảnh có khả năng liên quan đến test và 30 nhóm ứng viên chéo train–validation. [train_val_annotations_003](../data/working/label_review/relabel_001/policenta_review/train_val_annotations_003/README.md)

**Prompt 3B đã khóa `policenta_reviewed_v1`.** Bản khóa ban đầu có 216 ảnh và 432 khung `empty_space`, gồm 144 train, 52 validation và 20 test. Đã đối chiếu 212 ảnh train/validation chốt nhãn. Tạm gác 13 ảnh có khả năng liên quan đến test và 3 ảnh có đại diện chung nhóm cảnh. Kiểm tra dùng nhóm đã ghi, pHash và so khớp hình học; các cặp phát triển cần thiết được đối chiếu trực quan. 20 ảnh test và nhãn giữ nguyên byte từ `public_v0`. Chưa có lượt huấn luyện so sánh chính thức trên bản này. [Dataset card](../data/processed/policenta_reviewed_v1/dataset_card.md) · [Manifest](../data/processed/policenta_reviewed_v1/manifest.csv) · [Bản chọn nhóm](../data/processed/policenta_reviewed_v1/selection.json) · [Tệp khóa](../data/processed/policenta_reviewed_v1/lock.json)

**Rà nhãn Policenta v15 theo sáu nhóm.** Mình đã đối chiếu SHA-256 toàn bộ 1.045 ảnh, nhãn gốc và ZIP. Sổ rà ghi theo ảnh các quyết định kế thừa đã duyệt và các lượt xem mới. Các lô cần người dùng xác nhận có ảnh đánh dấu vùng cần xem. [Tiến độ và các lô cần xác nhận](../data/working/label_review/relabel_001/policenta_review/progress.md)

**Chốt phân loại và rà lại ảnh Policenta cũ.** Đã lập danh mục 933 ảnh, gồm 930 ảnh có quyết định rà và 3 ảnh giữ cùng nhóm test. Sổ ghi 142 ảnh đã chốt dương, 70 ảnh âm tính, 420 ảnh có tệp nhãn nháp nhóm 1, 273 ảnh chưa có khung nhóm 1 và còn nghi vấn, 0 ứng viên âm tính và 25 ảnh cách ly. Sau xác nhận của người dùng, đã đối chiếu kỹ thuật toàn bộ 930 ảnh ngoài nhóm test. Rà lại trực quan 70 ứng viên âm tính và 12 ảnh dương tính nháp cũ, chốt thêm 62 ảnh âm và 6 ảnh dương. [Danh mục và nhãn làm việc](../data/working/label_review/relabel_001/policenta_review/train_val_annotations_002/README.md)

**Nhãn làm việc Policenta train và validation.** Đã lập danh mục 933 ảnh, gồm 930 ảnh có quyết định rà và 3 ảnh giữ cùng nhóm test. Sổ ghi 136 ảnh đã chốt dương, 8 ảnh âm tính, 424 ảnh có tệp nhãn nháp nhóm 1, 267 ảnh chưa có khung nhóm 1 và còn nghi vấn, 70 ứng viên âm tính và 25 ảnh cách ly. Rà lại 10 ảnh mẫu và chốt thêm 5 ảnh dương. [Danh mục và nhãn làm việc](../data/working/label_review/relabel_001/policenta_review/train_val_annotations_001/README.md)

**Hoàn tất lượt rà ảnh train và validation Policenta.** Đã xem 75 ảnh train và 27 ảnh validation chưa được rà, ngoài nhóm test được bảo vệ. Chốt dương 15 ảnh với 65 khung, đưa 86 ảnh vào hàng đợi xác nhận và cách ly 1 ảnh. Sổ hiện có 149 ảnh chốt dương, 10 ảnh xác nhận âm, 767 ảnh chờ xác nhận và 25 ảnh cách ly. Còn 0 train và 2 validation chưa rà. Đã đối chiếu tệp gốc của 102 ảnh, trạng thái nhóm test được bảo vệ và mã kiểm tra tệp khóa public_v0. [Quyết định và bảng lô 83–94](../data/working/label_review/relabel_001/policenta_review/progress.md)

**Lượt rà 200 ảnh Policenta.** Đã xem 120 ảnh train và 80 ảnh validation. Chốt dương 14 ảnh với 78 khung, đưa 184 ảnh vào hàng đợi xác nhận và cách ly 2 ảnh. Sổ hiện có 134 ảnh chốt dương, 10 ảnh xác nhận âm, 681 ảnh chờ xác nhận và 24 ảnh cách ly. Còn 75 train và 29 validation chưa rà. Đã đối chiếu tệp gốc của 200 ảnh, trạng thái nhóm test được bảo vệ và mã kiểm tra tệp khóa public_v0. [Quyết định và bảng lô 63–82](../data/working/label_review/relabel_001/policenta_review/progress.md)

**Rà tiếp Policenta.** Người dùng xác nhận POL55-05 A=1. Ảnh có ba khung empty_space A, B và E. Đã xem thêm 11 ảnh train và 15 ảnh validation, chốt dương 1 ảnh và đưa 25 ảnh vào hàng đợi xác nhận. Sổ hiện có 120 ảnh chốt dương, 10 ảnh xác nhận âm, 497 ảnh chờ xác nhận, 22 ảnh cách ly và 396 ảnh chưa rà. Đã đối chiếu các quyết định thuộc nhóm test được bảo vệ và SHA-256 của tệp khóa public_v0 trước và sau lượt rà. [Lô 60](../data/working/label_review/relabel_001/policenta_60_da_ra/review.md) · [Lô 61](../data/working/label_review/relabel_001/policenta_61_da_ra/review.md) · [Lô 62](../data/working/label_review/relabel_001/policenta_62_da_ra/review.md)

**Prompt 5 đang rà nhãn PS MART.** Đã duyệt 9 trong 49 ảnh, gồm 7 ảnh của lô 2. Hai lượt thử mô hình của Prompt 4 đã hoàn tất. [Gói rà PS MART](../data/working/label_review/psmart_review_001/labeling_rules.md) · [Sổ thực nghiệm](EXPERIMENTS.md).

**Lô thử ban đầu.** Lô thử gồm 5 ảnh train gốc Policenta và 5 ảnh train gốc FYP, ngoài các nhóm trùng hoặc nghi trùng đã biết và ngoài public_v0. Đã kiểm tra hash 10 ảnh, làm bảng ảnh gốc ẩn nhãn và ghi 12 nhận xét theo sáu nhóm. Kết quả lượt đầu dùng để thử quy tắc trước khi rà Policenta theo lô. Bộ kiểm tra public_v0 chạy đạt sau khi chuẩn bị lô. [Quy tắc](../data/working/label_review/relabel_001/labeling_rules.md) · [Lô thử](../data/working/label_review/relabel_001/pilot.md)

| Hạng mục | Trạng thái |
|---|---|
| Môi trường và audit kỹ thuật | **Đã kiểm chứng.** Có log và báo cáo ở các mục bên dưới. |
| Quy tắc nhãn, quyết định dùng ảnh và nhóm trùng | **Đủ cho `public_v0`.** Trong nhật ký có 29 ảnh giữ nhãn dương, 10 ảnh xác nhận âm tính và 26 ảnh có bản nhãn sửa. DG001 được xác nhận cùng kệ. Còn 1.578 mục `pending` trong hàng đợi public. |
| Dataset cho huấn luyện đối chiếu | **`public_v5`.** 1.344 train, 398 validation và 181 test. |
| Trọng số và run mô hình | **Đã huấn luyện và chấm cả ba detector trên `public_v5`.** Checkpoint, ngưỡng và phép đo trên cùng dữ liệu được ghi trong [sổ thực nghiệm](EXPERIMENTS.md#so-sánh-chính-thức-prompt-6a-trên-public_v5). |
| Bộ đánh giá PS MART | **Đang rà.** Đã duyệt 6 ảnh dương với 13 vùng trống và 3 ảnh âm tính. Còn 40 ảnh chờ nhãn. Đề xuất giữ riêng để kiểm thử tại cửa hàng. |
| Demo nhận ảnh kệ mới | **Đã chạy trên trình duyệt cục bộ.** Đã thử ảnh tải lên và ảnh mẫu bằng checkpoint thật ở kích thước desktop và điện thoại. [Hướng dẫn](WEB_DEMO.md) |

## Môi trường đã kiểm tra

Tài khoản Windows hiện tại tạo, đọc và xóa thành công một tệp thử trong workspace với quyền người dùng thường. Launcher của dự án chạy từ thư mục `docs` và tự xác định đúng root. Kiểm tra ảnh PNG, pHash, YAML và `pip check` đều đạt. Không thay quyền Windows hay cài thêm thư viện trong lượt bàn giao.

| Mục | Giá trị thực tế |
|---|---|
| Workspace | `D:\PSMart_CV` |
| Python | `D:\PSMart_CV\.venv\Scripts\python.exe` (3.11.9 x64) |
| Site-packages | `D:\PSMart_CV\.venv\Lib\site-packages` |
| Pip cache | `D:\PSMart_CV\.cache\pip` |
| `tempfile.gettempdir()` | `D:\PSMart_CV\.cache\tmp` |
| Dung lượng và GPU | 432,23 GiB trống trên D. RTX 4060 Laptop, 8188 MiB, driver 616.87 qua `nvidia-smi`. |
| Môi trường huấn luyện | Torch `2.9.1+cu128`, Torchvision `0.24.1+cu128`, Ultralytics `8.4.40`. Nhân ma trận và Torchvision NMS chạy thành công trên CUDA 12.8. `pip check` đạt. |

Xem [nhật ký môi trường](../outputs/environment/handoff-check-20261204T235741-8f02e3.txt) và [quy tắc lưu trữ](WINDOWS_STORAGE.md). Công cụ terminal mặc định của Codex gặp lỗi khởi tạo sandbox trong lượt này. Phép thử ghi và kiểm tra môi trường chạy thành công qua lệnh được phép, với tài khoản Windows hiện tại và không có token quản trị.

Prompt 4 kiểm tra lại cùng interpreter, site-packages, pip cache và temp. Thư mục Torch Hub thực tế là `D:\PSMart_CV\.cache\torch\hub`, tệp cấu hình Ultralytics ở `D:\PSMart_CV\.config\ultralytics\Ultralytics\settings.json`. [Báo cáo CUDA, pip và đường dẫn](../outputs/environment/prompt4-environment.json) · [Phiên bản huấn luyện đã ghim](../requirements-training.txt).

## Dữ liệu và bằng chứng

### Policenta v15

ZIP và bản giải nén nằm riêng trong `data/raw/public/policenta_v15/`. Giữ lại lượt audit đã có vì SHA-256 của ZIP và từng ảnh, nhãn đối chiếu đều khớp manifest audit. Bản thực nhận có **1.045/1.045 ảnh đọc được** (727 train, 206 validation, 112 test), 1.045 tệp nhãn ghép được, 8 tệp nhãn rỗng và 5 dòng sai số cột trong 2 ảnh. Số ảnh thực nhận khác con số 1.050 công bố. YAML khai báo `0: Void`, còn README mô tả `Empty-space`. Prompt 3B áp dụng ánh xạ cho các khung đã duyệt trong `public_v0`.

- [Báo cáo kỹ thuật](../outputs/audits/policenta_v15_20261204T135612Z_777c7ec0/report.json), [hàng đợi rà nhãn](../outputs/audits/policenta_v15_20261204T135612Z_777c7ec0/review_queue.csv) và [manifest nháp](../outputs/audits/policenta_v15_20261204T135612Z_777c7ec0/image_manifest_draft.csv).
- [Hồ sơ nguồn, checksum và giấy phép](../data/provenance/policenta_v15.source.json). Đã kiểm tra lại cả 2.093 tệp trong export khớp ZIP theo SHA-256.

### FYP v4

**Đã đóng gói `fyp_approved/v001` theo xác nhận của người dùng.** Bộ chung có 356 ảnh khác nhau và 1.402 khung `empty_space`, gồm 17 ảnh giữ nhãn đã chốt, 330 ảnh dùng nhãn làm việc và 9 ảnh dùng nhãn nguồn vì chưa có khung nháp. Danh mục tệp nguồn có 444 dòng, gồm cả 88 bản sao trùng byte. Nhóm test FYP và ảnh liên quan đến test Policenta nằm trong gói làm việc riêng. [Bộ FYP đã chốt](../data/processed/fyp_approved/v001/dataset_card.md) · [Danh mục 356 ảnh](../data/processed/fyp_approved/v001/manifest.csv)

Trước lượt người dùng xác nhận theo lô, gói nhãn làm việc có đủ **497 tệp ảnh FYP v4**. Đã rà toàn bộ 356 ảnh khác nhau theo SHA-256 trong phạm vi train và validation nguồn sau khi tách các ảnh liên quan đến test. Có 17 ảnh đã chốt toàn ảnh với 51 khung `empty_space`. Trong 339 ảnh còn điểm chưa rõ, 330 ảnh có tệp nhãn nháp với 1.336 khung. 53 tệp giữ theo tập test FYP hoặc do liên quan đến test Policenta có nhãn gốc trong gói. [Gói nhãn làm việc FYP v4](../data/working/label_review/relabel_001/fyp_review/annotations_003/README.md)

ZIP và bản giải nén nằm riêng trong `data/raw/public/fyp_v4/`. Cả 997 tệp trong export khớp ZIP theo SHA-256. Giấy phép CC BY 4.0 được ghi trong `data.yaml` và README đi kèm. Có **497/497 ảnh JPEG 640 × 640 đọc được** (350 train, 97 validation, 50 test) và 497 tệp nhãn ghép được. Lớp `0: 100- O-O-S` có 3.214 box hợp lệ về tọa độ và 44 ảnh cần rà diện tích box bất thường. Không phát hiện nhãn thiếu, rỗng, mồ côi hoặc lỗi cú pháp. Có 99 nhóm trùng byte, mỗi nhóm gồm một cặp trong cùng split và có nhãn TXT trùng byte.

Đã xuất 497 overlay và chọn 120 mẫu rà đại diện. Một số ảnh thực nhận là ảnh xám ghép nhiều cảnh kệ. Cần rà vùng ghép và nguy cơ lặp cảnh thành phần. So pHash cả khung và phép thử cắt viền nhẹ chỉ tìm được các dạng tương đồng nhất định, chưa kiểm chứng trùng từng mảnh trong ảnh ghép. Nghĩa và độ đầy đủ của lớp vẫn chờ duyệt.

- [Báo cáo kỹ thuật](../outputs/audits/fyp_v4_20261204T165933Z_edb8e16b/report.json), [mẫu rà đại diện](../outputs/audits/fyp_v4_20261204T165933Z_edb8e16b/representative_samples.csv) và [hàng đợi đầy đủ](../outputs/audits/fyp_v4_20261204T165933Z_edb8e16b/review_queue.csv).
- [Manifest nháp](../data/manifests/fyp_v4.audit_draft.csv) giữ `source_split`, `needs_review` và để trống split dự án. [Hồ sơ nguồn](../data/provenance/fyp_v4.source.json) ghi ZIP, phiên bản và bằng chứng giấy phép. Ngày tải chưa được xác nhận.

### PS MART `batch_001`

**49/49 ảnh JPEG** nằm trực tiếp tại `data/raw/psmart/batch_001/`. Đã đối chiếu tên tệp, kích thước, SHA-256 và pHash với manifest đã có. Cả ba contact sheet đều mở được. Không có tệp ảnh lỗi hoặc nhãn mới trong batch. Không có EXIF thời gian chụp để suy ra buổi chụp.

- [Manifest PS MART](../data/manifests/psmart_batch_001.csv) có 49 dòng `source=psmart`, `import_batch=batch_001`. Mã kệ, buổi chụp, nhóm và split còn trống.
- [Báo cáo kiểm kê và gợi ý nhóm cùng khu vực](../outputs/audits/psmart_batch_001_20261204T234709+0700_11ac47/report.md), contact sheet [trang 1](../outputs/audits/psmart_batch_001_20261204T234709+0700_11ac47/contact_sheet_01.jpg), [trang 2](../outputs/audits/psmart_batch_001_20261204T234709+0700_11ac47/contact_sheet_02.jpg), [trang 3](../outputs/audits/psmart_batch_001_20261204T234709+0700_11ac47/contact_sheet_03.jpg).

#### Prompt 5 — Gói rà tại cửa hàng

Đã giải mã và đối chiếu SHA-256 của cả 49 ảnh lần nữa. Gói rà tạo 49 bản làm việc giữ nguyên byte và 12 mục nhóm ứng viên. Manifest lưu ghi chú về nhóm, chất lượng ảnh và các nhãn đã xác nhận. [Hàng đợi](../data/working/label_review/psmart_review_001/review_queue.csv) · [Nhật ký](../data/working/label_review/psmart_review_001/review_log.csv).

Đã đối chiếu các góc trùng cảnh, vùng phản xạ, che khuất và nhiều mặt kệ trong cùng khung. #002 và #006 chồng lấn trên dãy đồ uống, #009 và #030 nghi cùng tủ kính, #019 và #029 chồng lấn trên kệ có giỏ. 12 mục liên quan đến 31 ảnh, gồm cả quan hệ cùng khu vực hoặc chồng cảnh phụ. Số nhóm độc lập và buổi chụp vẫn chưa xác định. [Danh sách nhóm](../data/working/label_review/psmart_review_001/group_candidates.csv) · [Bảng nhóm 1](../data/working/label_review/psmart_review_001/evidence/groups_01.jpg) · [Bảng nhóm 2](../data/working/label_review/psmart_review_001/evidence/groups_02.jpg).

Đề xuất giữ riêng các ảnh đủ điều kiện để kiểm tra tại cửa hàng. `psmart_test` chờ hoàn tất rà bộ ảnh. #011 đã duyệt dương tính với đúng hai vùng A và B. #046 được xác nhận âm tính sau khi loại A là khoảng hở và rà toàn ảnh. Hai nhãn YOLO đã xuất trong bản làm việc. Khung A của #016 đã nới lần hai và chờ xác nhận. [Nhãn #011](../data/working/label_review/psmart_review_001/labels/011.txt) · [Nhãn #046](../data/working/label_review/psmart_review_001/labels/046.txt) · [Khung #016 đã nới](../data/working/label_review/psmart_review_001/evidence/response_016_candidate_a_v3.jpg).

Lô 2 gồm #002, #004, #009, #012, #015, #019, #032, #039, #041 và #047 từ các kệ chính khác nhau theo đối chiếu ban đầu. Bảng ban đầu đánh dấu 10 vùng gợi ý trên 9 ảnh. Riêng #039 cần rà toàn ảnh. [Bảng lô 2, trang 1](../data/working/label_review/psmart_review_001/evidence/batch_002_marked_01.jpg) · [Trang 2](../data/working/label_review/psmart_review_001/evidence/batch_002_marked_02.jpg).

Phản hồi lô 2 xác nhận A ở #002, #009, #012, #015 và #047. Các khung này đã lưu nháp và chờ chốt đủ vùng theo toàn ảnh. #019 đã bác A và B rồi được xác nhận âm tính trên toàn ảnh. Người rà cũng bác #012-B và #032-A, giữ #004-A ở trạng thái chưa rõ, xác nhận #039 âm tính trên toàn ảnh. Khung #041-A còn chờ nhận xét và có bản cận với mũi tên. [Nhật ký rà](../data/working/label_review/psmart_review_001/review_log.csv) · [#019 âm tính](../data/working/label_review/psmart_review_001/labels/019.txt) · [#039 âm tính](../data/working/label_review/psmart_review_001/labels/039.txt) · [#041 phóng to](../data/working/label_review/psmart_review_001/evidence/batch_002_zoom_041_arrow.jpg) · [#047 phóng to](../data/working/label_review/psmart_review_001/evidence/batch_002_zoom_047.jpg).

Sau lượt rà lại, #015 và #047 đã chốt với đúng một khung A mỗi ảnh. Người rà xác nhận cả sáu khung bổ sung từ ảnh cắt. Đã chốt #002 có 3 vùng, #009 có 4 vùng và #012 có 2 vùng, với B của #012 đã bị bác. #016, #041, #004 và #032 còn trong bảng cần xem thêm. [Nhãn #002](../data/working/label_review/psmart_review_001/labels/002.txt) · [Nhãn #009](../data/working/label_review/psmart_review_001/labels/009.txt) · [Nhãn #012](../data/working/label_review/psmart_review_001/labels/012.txt) · [Bảng 4 ảnh cần xem thêm](../data/working/label_review/psmart_review_001/evidence/batch_002_closeout_pending.jpg).

Đã ghi quy tắc thống nhất về hàng còn một phần, hàng lùi, cách đếm và đặt biên khung. Phạm vi đánh giá ảnh nhiều kệ còn chờ lựa chọn. Các quyết định nhãn hiện có tiếp tục được ghi trong manifest. [Quy tắc chung](DATASET_GUIDE.md#quy-tắc-gán-empty_space) · [Ví dụ PS MART](../data/working/label_review/psmart_review_001/labeling_rules.md#ranh-giới-nhãn).

Lượt kế tiếp có 4 ảnh còn mở và 6 ảnh mới. Đã tạo 5 khung gợi ý trên 4 ảnh mới. Hai ảnh #007 và #035 chờ rà toàn mặt kệ. [Trang 1](../data/working/label_review/psmart_review_001/evidence/batch_003_marked_01.jpg) · [Trang 2](../data/working/label_review/psmart_review_001/evidence/batch_003_marked_02.jpg).

Phản hồi của lượt này xác nhận #005-A và được hiểu là xác nhận cả A và B ở #014. Đã lưu ba khung nháp. Người rà bác A của #010, #018, #016 và #041, giữ #007 và #004 ở trạng thái chưa rõ, và nhận xét các khoảng ở #032 có vẻ là khoảng hở tự nhiên. Hai ảnh cắt của #035 khớp tầng giấy. Ảnh đối chiếu đánh dấu phần lưới lộ phía trên hàng để rà theo quy tắc phân loại. Trạng thái toàn ảnh của 10 ảnh tiếp tục chờ chốt. [Nhật ký](../data/working/label_review/psmart_review_001/review_log.csv) · [Đối chiếu #035](../data/working/label_review/psmart_review_001/evidence/batch_003_035_compare.jpg).

Người rà nghi #035 bị vơi lớp hàng phía trên. Nhật ký đã ghi giả thuyết này và còn chờ xác nhận hai vị trí có thường được xếp thêm lớp hàng hay không.

Lượt 4 gồm 10 ảnh. Trang đầu gom #005, #014 cần chốt đủ vùng và #010, #016, #041 cần rà toàn kệ sau khi bác khung cũ. Trang sau có 5 ảnh mới, với ba khung gợi ý ở #013 và #031. [Ảnh đã rà trước](../data/working/label_review/psmart_review_001/evidence/batch_004_review_01.jpg) · [Ảnh mới](../data/working/label_review/psmart_review_001/evidence/batch_004_review_02.jpg).

Đã đối chiếu ba ảnh cắt bổ sung với hai vị trí trên #005 và một vị trí trên #014. Cả ba được ghi để rà xem có phải chỗ bày bị bỏ trống. [Bảng đối chiếu](../data/working/label_review/psmart_review_001/evidence/batch_004_005_014_user_crops.jpg).

### Ảnh trùng và gần trùng giữa các nguồn, các split

Đã so **1.264.845 cặp** từ **1.591 tệp ảnh**, gồm trong cùng split, chéo split và chéo nguồn. Tìm thấy **99 cặp trùng byte**, toàn bộ trong cùng split của FYP, và **5 cặp gần nhau theo pHash** giữa Policenta và FYP. Bốn cặp gần nhau chéo split. Xem cạnh nhau, cả 5 cặp có bố cục và vị trí hàng gần như trùng nhưng số dòng nhãn khác nhau. Nhóm `DG001` chứa ảnh Policenta test và hai bản FYP validation. Cần giữ các bản cùng cảnh ngoài train/validation nếu ảnh đó dùng làm test. Không phát hiện cặp PS MART đạt ngưỡng trùng hoặc gần trùng trong phép so này. Các số trên là số tệp và số cặp quan sát được. Số mẫu độc lập vẫn chờ xác nhận nhóm.

- [Báo cáo đối chiếu](../outputs/audits/duplicate_check_20261204T165940Z_7709e8/report.md), [danh sách cặp](../outputs/audits/duplicate_check_20261204T165940Z_7709e8/matches.csv) và [ảnh so sánh 5 cặp chéo nguồn](../outputs/audits/duplicate_check_20261204T165940Z_7709e8/cross_source_contact.jpg).

### Kết quả Prompt 3A

Lượt `public_review_001` có 1.644 mục. Phần ưu tiên đầu gồm 4 nhóm liên nguồn và 9 ảnh thành viên, 10 ảnh Policenta có nhãn rỗng hoặc sai định dạng, 24 ảnh mẫu theo nguồn/split và 2 ví dụ ảnh ghép FYP. Đã kiểm tra 1.543 tệp ảnh minh họa và overlay bằng Pillow. SHA-256 của 3.135 tệp raw gồm hai ZIP, các ảnh/nhãn public và 49 ảnh PS MART vẫn khớp bằng chứng trước và sau khi tạo gói.

Ngày 05/12/2026, người dùng xác nhận **DG001 thuộc cùng một kệ**. Đã ghi `group_together` cho DG001. Nếu giữ ảnh Policenta của nhóm ở test, các bản liên quan phải nằm ngoài train/validation. Đây là quyết định giữ nhóm, các nhãn riêng vẫn chờ rà.

Cùng ngày, người dùng xác nhận năm ảnh Policenta `9ddf16f7e144fb74604d53f0`, `e38024d4e3a56ad95f42a16d`, `f017913c14a3e25bc06e73cb`, `58fa61aa08f60157c551e23f` và `ea715735ad6fde968ca431c2` không có vùng trống mục tiêu. Đã ghi `confirm_negative`. Người dùng xác nhận có vùng trống ở ba ảnh `1d309c56d864be2c5b14caab`, `975804fd458867a5074aa787` và `0767b5a332667ba9e73f2d18`. Cả ba đã ghi `relabel` và có bản nhãn làm việc. Hai ảnh nhãn rỗng `8cd36c89dff6c1915acdca6a` và `b4897377e0efbb0bddf0aa27` có vùng nghi trống chưa xác nhận nên vẫn ghi `pending` kèm ghi chú.

Ảnh `0767b5a332667ba9e73f2d18` đã có bản nhãn làm việc với ba khung B, C và D. B giữ tọa độ dòng 2. C dùng hình chữ nhật bao vùng đa giác đã được xác nhận ở dòng 3. D là vùng mới ở tầng trên cùng, với biên ước lượng theo mép thùng trên ảnh gốc. Khung A ở dòng 1 bị loại khỏi bản sửa theo xác nhận của người dùng. Tệp nhãn giữ mã lớp nguồn `0` cho ảnh này. [Nhãn sửa](../data/working/label_review/public_review_001/corrected_labels/0767b5a332667ba9e73f2d18.txt) · [Ảnh đối chiếu](../data/working/label_review/public_review_001/evidence/0767b5a332667ba9e73f2d18_corrected.jpg).

Ảnh `975804fd458867a5074aa787` đã có bản nhãn làm việc với năm khung. A–D là hình chữ nhật bao bốn đa giác nhãn nguồn được người dùng xác nhận. E là khoảng trống mới phía trên hàng chai cam ngay trên A, với biên ước lượng theo ảnh gốc. Tệp giữ mã lớp nguồn `0` cho ảnh này. [Nhãn sửa](../data/working/label_review/public_review_001/corrected_labels/975804fd458867a5074aa787.txt) · [Ảnh đối chiếu](../data/working/label_review/public_review_001/evidence/975804fd458867a5074aa787_corrected.jpg).

Ảnh `1d309c56d864be2c5b14caab` có nhãn nguồn rỗng. Bản làm việc có sáu khung A–F từ các ảnh cắt 1, 2, 3, 4, 5 và 7 mà người dùng chỉ. Ảnh cắt 4 và 6 cùng chỉ khe giữa chai xanh và chai trắng, được ghi thành một khung. Biên các khung được ước lượng trên ảnh gốc 416 × 416. [Nhãn sửa](../data/working/label_review/public_review_001/corrected_labels/1d309c56d864be2c5b14caab.txt) · [Ảnh đối chiếu](../data/working/label_review/public_review_001/evidence/1d309c56d864be2c5b14caab_corrected.jpg).

Ảnh `b4897377e0efbb0bddf0aa27` cũng giữ `pending`. Người rà nghi có khoảng trống phía trên chồng hộp xanh, nhưng ảnh toàn cảnh chưa cho thấy đó là vùng trưng bày bị trống hay phần nền phía sau.

Ở mẫu `08f359f6358767eb411011bd`, người dùng rà cả bốn khung A–D và xác nhận không thấy vùng trống nào khác trên toàn ảnh. Đã ghi `confirm_negative`. [Ảnh đối chiếu A–D](../data/working/label_review/public_review_001/evidence/08f359f6358767eb411011bd_candidates.jpg).

Trong lô thứ nhất, người dùng xác nhận giữ nhãn của ảnh 1 và 4. Ảnh 2, 3, 5 và 6 có nhận xét theo khung và vẫn chờ xác nhận các vùng chưa rõ. Ở ảnh 6, người dùng xác nhận B, D, F và G là vùng trống và H khoanh nhầm. A, C và E phía sau hàng vẫn chờ rà. [Bảng rà sáu ảnh](../data/working/label_review/public_review_001/evidence/policenta_void_batch_001.jpg) · [Ảnh 6 phóng to](../data/working/label_review/public_review_001/evidence/1294381f7f41e4812ed44b89_backshelf_detail.jpg).

Trong lô thứ hai, ảnh 3 và 6 được duyệt giữ nhãn, là hai ảnh dương đầu tiên đã duyệt trong test. Ảnh 3 thuộc DG001 và giữ liên kết nhóm đã ghi trước đó. Ảnh 1 bỏ D. Ảnh 4 bỏ A và B. Ảnh 2 bổ sung năm vùng và ảnh 5 bổ sung một vùng. Hai cặp ảnh cắt 4/7 và 6/8 cùng chỉ một vị trí trong mỗi cặp. Biên khung bổ sung được ước lượng trên ảnh gốc. [Bảng rà lô thứ hai](../data/working/label_review/public_review_001/evidence/policenta_void_batch_002.jpg) · [Bốn ảnh đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_002_corrected.jpg).

Sau lô thứ ba, Policenta có quyết định cho 23/1.045 ảnh, gồm 4 ảnh dương và 1 ảnh âm tính trong test. Trong lô này, ảnh 2, 3, 4 và 6 được duyệt giữ nhãn. Ảnh 1 bỏ khung A vì đó là khoảng hở tự nhiên, giữ B và C trong bản nhãn làm việc. Ảnh 5 bỏ A và B vì đó là khoảng hở tự nhiên phía trên hàng, giữ C và D. [Bảng rà lô thứ ba](../data/working/label_review/public_review_001/evidence/policenta_void_batch_003.jpg) · [Ảnh 1 đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_003_corrected.jpg) · [Ảnh 5 đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_003_img5_corrected.jpg).

Đã kiểm tra trực tiếp 23 ảnh và nhãn đã duyệt. Train có 11 ảnh (8 dương, 3 âm, 20 khung), validation có 7 ảnh (5 dương, 2 âm, 20 khung) và test có 5 ảnh (4 dương, 1 âm, 16 khung). Tất cả ảnh đọc được, các khung được chọn hợp lệ và trong nhóm ảnh này chưa gặp cặp trùng byte hay cặp nghi trùng trong báo cáo audit. Một ảnh test thuộc DG001 nên cần bảo vệ các thành viên liên quan khi thêm nguồn. Chuẩn bị sáu ảnh test tiếp theo để bổ sung số trường hợp được duyệt trước khi khóa dữ liệu. [Bảng rà lô thứ tư](../data/working/label_review/public_review_001/evidence/policenta_void_batch_004.jpg).

Sau lô thứ tư, Policenta có quyết định cho 28/1.045 ảnh. Ảnh 2 giữ C, ảnh 3 giữ A và B, ảnh 6 giữ B trong các bản nhãn sửa. Ảnh 4 và 5 được duyệt giữ nhãn nguồn. Ảnh 1 có khung A bị xác nhận khoanh sai, còn chờ xác nhận toàn ảnh trước khi ghi âm tính. Test hiện có 10 ảnh đã chốt, gồm 9 ảnh dương và 1 ảnh âm tính. [Ba ảnh đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_004_corrected.jpg).

Lô thứ năm mở rộng lên 10 ảnh theo yêu cầu, gồm 3 train, 3 validation và 4 test. Giữ số ảnh và chữ trên khung của sáu ảnh đầu. Trong lúc chọn ảnh, ảnh test `4505f0d45acb6c0e63244dd2` có bố cục tầng tương tự ảnh train `01a969e6d820dc1d6dac618e`, còn ảnh train `07bf85a149e25f00f29a7d93` có cách bày tương tự ảnh test `2a7d92566d569b6f85cccc2c`. Hai ứng viên vẫn chờ đối chiếu và đã được thay bằng ảnh khác trong lô này. [Bảng rà 10 ảnh lô thứ năm](../data/working/label_review/public_review_001/evidence/policenta_void_batch_005_10.jpg) · [Ảnh đối chiếu bố cục của cặp đầu tiên](../data/working/label_review/public_review_001/evidence/policenta_void_batch_005_shelf_check.jpg).

Lô thứ năm đã chốt 9/10 ảnh. Ảnh 1, 2, 3, 4 và 8 giữ nhãn nguồn. Ảnh 5 bỏ B và C, ảnh 6 bỏ C, ảnh 9 bỏ A và B, ảnh 10 bỏ A. Ảnh 7 giữ `pending` vì người dùng chưa xác định được vùng. Policenta hiện có quyết định cho 37/1.045 ảnh. [Bốn ảnh đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_005_10_corrected.jpg).

Lô thứ sáu đã chốt đủ 10 ảnh. Ảnh 5, 6, 9 và 10 giữ nhãn nguồn. Ảnh 1 bỏ B và D, ảnh 2 bỏ C, ảnh 7 bỏ A, C và D, ảnh 8 bỏ B. Người dùng xác nhận A ở ảnh 3 và A, B ở ảnh 4 là khoảng hở phía trên hàng và toàn bộ hai ảnh không có vùng trống mục tiêu. Đã ghi cả hai là `confirm_negative`. Policenta hiện có quyết định cho 47/1.045 ảnh. [Bảng rà lô thứ sáu](../data/working/label_review/public_review_001/evidence/policenta_void_batch_006_10.jpg) · [Bốn ảnh đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_006_10_corrected.jpg) · [Hai ảnh xem toàn kệ](../data/working/label_review/public_review_001/evidence/policenta_void_batch_006_img3_4_full.jpg).

Lô thứ bảy có 10 ảnh chưa rà, gồm 4 train, 3 validation và 3 test. Đã tạm gác ảnh test `6994d1b61a9e0780af722dcb` vì dãy sản phẩm và bảng giá tương tự ảnh test `3f67c74158d95730558b3123` đã duyệt. Cặp này cần đối chiếu trước khi tính là hai ảnh độc lập. [Bảng rà lô thứ bảy](../data/working/label_review/public_review_001/evidence/policenta_void_batch_007_10.jpg).

Lô thứ bảy đã chốt đủ 10 ảnh. Ảnh 1, 3, 5, 6 và 8 giữ nhãn nguồn. Ảnh 2 bỏ A, ảnh 4 bỏ A và B, ảnh 9 bỏ B. Người dùng xác nhận toàn kệ ở ảnh 7 và 10 không có vùng trống mục tiêu, đã ghi `confirm_negative` cho cả hai. Policenta hiện có quyết định cho 57/1.045 ảnh. [Ba ảnh đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_007_10_corrected.jpg).

Lô thứ tám có 10 ảnh chưa rà, gồm 5 train, 3 validation và 2 test. Tạm gác hai ứng viên `0f2b6dcfede56a1b7ccbdd54` và `4cd568aa9ca9bbfe29bf4438` do có thể là góc chụp khác của kệ đã duyệt. Nhật ký ghi các ảnh đối chiếu. [Bảng rà lô thứ tám](../data/working/label_review/public_review_001/evidence/policenta_void_batch_008_10.jpg).

Lô thứ tám đã chốt 8/10 ảnh. Ảnh 2, 6, 7, 8 và 9 giữ nhãn nguồn. Ảnh 1 giữ A và C, ảnh 4 chỉ giữ C và ảnh 5 chỉ giữ D. Hai ảnh cắt gửi khi rà ảnh 3 đều khớp với ảnh 3. Cần xác nhận hai vị trí là vùng trống mới hay ví dụ về khoảng hở có hàng phía sau. Ảnh 10 có khung nguồn sai và còn chờ xác nhận toàn kệ. [Ảnh 1 đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_008_img1_corrected.jpg) · [Ảnh 4 và 5 đã sửa](../data/working/label_review/public_review_001/evidence/policenta_void_batch_008_10_corrected.jpg) · [Vị trí hai ảnh cắt trên ảnh 3](../data/working/label_review/public_review_001/evidence/policenta_void_batch_008_img3_crop_locations.jpg).

Đã kiểm tra kỹ thuật 65 ảnh Policenta đã chốt, gồm 24 train (18 dương, 6 âm, 36 khung), 19 validation (17 dương, 2 âm, 46 khung) và 22 test (20 dương, 2 âm, 53 khung). Tất cả ảnh đọc được và khung hợp lệ. Bản xem trước giữ split nguồn, SHA-256, đường dẫn ảnh, nhãn nguồn, nhãn dự kiến đóng gói và bằng chứng rà. Năm ứng viên nghi cùng cảnh và các ảnh chưa duyệt nằm ngoài danh sách. [Manifest xem trước](../data/working/label_review/public_review_001/public_v0_preview.json).

### Kết quả Prompt 3B

Đã khóa `data/processed/public_v0/` ngày 05/12/2026. Khi đối chiếu các ảnh Policenta đã duyệt, dự án giữ một ảnh đại diện cho mỗi nhóm nghi cùng kệ đã xử lý và tạm gác 5 ảnh trong danh sách 65 ảnh. Ưu tiên ảnh test khi nhóm có ảnh thuộc test. Hai ảnh chưa chốt ở lô 8 và các ảnh chưa duyệt nằm ngoài bản này. [Quyết định giữ nhóm](../data/manifests/public_v0.selection.json).

| Split nguồn | Ảnh | Có vùng trống | Không có vùng trống | Khung |
|---|---:|---:|---:|---:|
| Train | 23 | 17 | 6 | 35 |
| Validation | 17 | 15 | 2 | 41 |
| Test | 20 | 18 | 2 | 50 |
| Tổng | 60 | 50 | 10 | 126 |

Ảnh đóng gói đọc được và khớp SHA-256 với ảnh xuất 416 × 416. Mỗi ảnh có đúng một nhãn TXT. Có 10 nhãn rỗng đã được xác nhận âm tính. Kiểm tra biên và diện tích khung, ID lớp `0: empty_space`, ảnh trùng byte và nhóm đã biết chéo split đều đạt. Đã xem overlay của ba tập và chạy kiểm tra lại gói đã khóa. Chạy lại lệnh tạo dữ liệu bị từ chối, với SHA-256 của `lock.json` trước và sau trùng nhau. Tập test chỉ có hai ảnh âm tính nên số liệu về báo nhầm trên ảnh không có vùng trống sẽ có phạm vi hạn chế.

Sau khi khóa, 3.135 tệp raw đều khớp SHA-256 đã lưu, gồm hai ZIP, ảnh và nhãn của hai nguồn public, cùng 49 ảnh PS MART.

- [Cấu hình dữ liệu](../data/processed/public_v0/data.yaml), [manifest](../data/processed/public_v0/manifest.csv), [dataset card](../data/processed/public_v0/dataset_card.md) và [tệp khóa](../data/processed/public_v0/lock.json).
- Overlay đọc từ nhãn đã đóng gói. [Train](../data/processed/public_v0/overlays/train.jpg) · [Validation](../data/processed/public_v0/overlays/val.jpg) · [Test](../data/processed/public_v0/overlays/test.jpg).
- SHA-256 của manifest là `b1bdb21a84dbe17c25d445c855d92274c794006970efd9a675de96fed9712547`. Khi làm phiên bản kế tiếp, bảo vệ cả 20 ảnh test và các ảnh liên quan khỏi train/validation. Nhóm `DG001` gồm một ảnh Policenta test đã khóa và hai ảnh FYP. Tệp khóa ghi các thành viên này và các nhóm nghi cùng cảnh đã tạm gác.

## Kết quả Prompt 4

Hai mô hình dùng cùng manifest `public_v0` và cùng 23 ảnh train, 17 ảnh validation. Ảnh test được giữ riêng. SHA-256 của manifest và tệp khóa vẫn khớp giá trị ghi ở Prompt 3B. YOLO dùng bản sao train/validation trong chính thư mục run để giữ cache nhãn ngoài dataset đã khóa. [Nguồn và SHA-256 của hai checkpoint COCO](../models/pretrained/checkpoints.json).

| Mô hình | Chạy thực tế | Bằng chứng |
|---|---|---|
| SSDLite320–MobileNetV3 Large | 1 epoch, batch 2, 12 bước, FP32 ở 320 × 320. Đã nạp lại checkpoint và suy luận 17 ảnh validation. | [Tóm tắt](../outputs/train/prompt4_ssdlite_20261205T003750Z_0nuyyccv/ssdlite320/run.json) · [Loss từng bước](../outputs/train/prompt4_ssdlite_20261205T003750Z_0nuyyccv/ssdlite320/train_loss.jsonl) · [Checkpoint](../outputs/train/prompt4_ssdlite_20261205T003750Z_0nuyyccv/ssdlite320/checkpoint.pt) · [Overlay adapter](../outputs/train/prompt4_ssdlite_20261205T003750Z_0nuyyccv/ssdlite320/adapter_overlay.jpg) · [Overlay dự đoán](../outputs/train/prompt4_ssdlite_20261205T003750Z_0nuyyccv/ssdlite320/validation_overlay.jpg) |
| YOLO11n | 1 epoch, batch 4, 6 bước, FP32 với `imgsz=416`. Loader validation xử lý 17 ảnh, pad batch lên 448 × 448. Đã nạp lại `last.pt` và suy luận hai ảnh validation để kiểm tra tọa độ. | [Tóm tắt](../outputs/train/prompt4_yolo_20261205T003756Z_btxedrv6/yolo11n/summary.json) · [Loss từng bước](../outputs/train/prompt4_yolo_20261205T003756Z_btxedrv6/yolo11n/batch_losses.csv) · [Checkpoint](../outputs/train/prompt4_yolo_20261205T003756Z_btxedrv6/yolo11n/train/weights/last.pt) · [Overlay ảnh có vùng trống](../outputs/train/prompt4_yolo_20261205T003756Z_btxedrv6/yolo11n/val_08942797646ab45a94a904de.jpg) · [Overlay ảnh âm tính](../outputs/train/prompt4_yolo_20261205T003756Z_btxedrv6/yolo11n/val_58fa61aa08f60157c551e23f.jpg) |

Mọi loss đã ghi đều hữu hạn. Adapter SSDLite đổi nhãn YOLO `0` sang foreground `1` nội bộ và đổi `xywh` chuẩn hóa sang `xyxy` pixel. Sai số lớn nhất khi đưa box từ 320 × 320 về ảnh gốc đo được khoảng `0,0000153` pixel. Torchvision SSD chọn mẫu nền dựa trên số anchor khớp đối tượng của từng ảnh. Batch cuối chỉ có một ảnh âm tính nên loss và gradient đều bằng 0. Đây là điểm cần ghi nhận khi chốt cấu hình baseline chính thức.

Hai overlay cho thấy còn nhiều khung báo nhầm ở ngưỡng dùng để xem tọa độ. YOLO11n đạt mAP50 bằng 0 trên validation ở lượt này. Dùng kết quả làm bằng chứng về đọc dữ liệu, huấn luyện, lưu và nạp checkpoint. Việc chấm chất lượng và đo tốc độ thuộc thực nghiệm chính thức. [Kết quả validation của YOLO11n](../outputs/train/prompt4_yolo_20261205T003756Z_btxedrv6/yolo11n/train/results.csv).

## Quyết định đang chờ và bước kế tiếp

Lịch 10 ngày là mốc tham khảo. Có thể hoàn thành sớm, kể cả trong 1–2 ngày, ngay khi đạt các tiêu chí trong [kế hoạch tổng thể](MASTER_PLAN.md#4-thứ-tự-triển-khai-và-điều-kiện-chuyển-bước).

**Ba mô hình của Prompt 6A đã có kết quả.** SSDLite320–MobileNetV3 Large là baseline, YOLO11n và YOLO11s là hai cấu hình đối chiếu trên cùng tập `empty_space` đã khóa. [Các bảng thống kê](EXPERIMENTS.md#so-sánh-chính-thức-prompt-6a-trên-public_v5)

**Cách thử demo đã chốt.** Người dùng có thể tải ảnh kệ bán lẻ chưa gặp trước đó để thử khoanh vùng trống. Ở luồng này, hệ thống dùng vị trí trên ảnh và hỗ trợ xác nhận hoặc báo nhầm. Dùng planogram khi có kệ đã đăng ký và muốn nêu tên mặt hàng. Số liệu so sánh ba mô hình lấy từ cùng một tập đã gán nhãn và giữ riêng. Ảnh ngẫu nhiên chưa gán nhãn dùng để quan sát kết quả demo.

1. Xác minh tải ảnh trên điện thoại thật và ghi lại demo cho [Prompt 7](CODEX_PROMPTS.md#prompt-7).
2. Khi mở rộng dữ liệu công khai, rà nhãn còn chờ và kiểm tra nhóm ảnh liên quan trước khi tạo phiên bản mới. Chỉ tạo `public_v1` nếu cả hai nguồn đạt yêu cầu. Giữ `public_v0` bất biến và bảo vệ test của bản này.
3. Chốt khung #016, rà lô 2 và các nhóm có bằng chứng trong [gói PS MART](../data/working/label_review/psmart_review_001/labeling_rules.md). Ghi nhóm kệ và buổi chụp/video nếu biết. Nếu bổ sung luồng nêu tên hàng, thu thập thêm ảnh tham chiếu và vị trí–sản phẩm dự kiến.
4. Quyết định dùng ảnh PS MART theo số nhóm độc lập. Nếu ít nhóm, ưu tiên kiểm tra riêng tại cửa hàng. Chỉ xét chia theo nhóm buổi chụp/video và ảnh gần trùng khi đủ điều kiện đánh giá độc lập.

`public_v5` là bản đã khóa dùng cho kết quả ba mô hình đã đo. `policenta_void_approved_v1` đã qua tiền kiểm cho mục tiêu G1. `policenta_void_g1_g5_v2` đã qua kiểm tra dữ liệu và smoke năm lớp. `mixed_v1` còn chờ dữ liệu PS MART đủ nhóm. PS MART chưa chia tập.

**Cách cập nhật tiến độ.** Sau mỗi prompt, ghi việc đã chạy, kết quả kiểm tra và đường dẫn tệp hoặc run làm bằng chứng. Ghi riêng mục cần người dùng xác nhận và chọn một prompt kế tiếp. Số liệu thực đo của mô hình chỉ cập nhật trong [sổ thực nghiệm](EXPERIMENTS.md) khi có run tương ứng.
