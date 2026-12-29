# Đánh giá tiến độ ngày 12/12/2026

Ngày đánh giá theo Asia/Saigon. Đối chiếu MASTER_PLAN, CODEX_PROMPTS, PROJECT_STATUS, mã nguồn, manifest và log thực tế trong workspace `D:\PSMart_CV`.

## Kết luận

Phần thực nghiệm public đã hoàn thành vòng so sánh ba detector và có thêm một lượt YOLO11n tăng cường ảnh hoàn tất. Dự án chưa đạt tiêu chí MVP vì chưa có ứng dụng tải ảnh/xác nhận chạy trên điện thoại, chưa hoàn tất đánh giá PS MART và chưa có bộ báo cáo, slide, video bàn giao.

Không quy đổi sang phần trăm tổng thể vì chưa có trọng số công việc và tiêu chí nghiệm thu định lượng cho từng phần. Khối lượng audit lớn không thay thế cho nghiệm thu luồng ứng dụng.

## Trạng thái theo tiêu chí nghiệm thu

| Hạng mục | Đánh giá | Bằng chứng hoặc phần thiếu |
|---|---|---|
| Môi trường trên D | Đạt kiểm tra lại | Launcher, bootstrap và cấu hình VS Code có sẵn. `public_v5 preflight` chạy đạt trong lượt đánh giá. |
| Audit và khóa dữ liệu public | Có bản dùng cho thực nghiệm | `public_v5`: 1.344 train, 398 validation, 181 test; manifest, hồ sơ nguồn, quyết định nhãn và tệp khóa có sẵn. Chất lượng ngữ nghĩa nhãn vẫn là giới hạn. |
| Chạy thử pipeline | Hoàn tất | Run Prompt 4 và pilot Prompt 6A có checkpoint, loss và dự đoán đã lưu. |
| So sánh ba detector | Hoàn tất vòng đầu | Cùng `public_v5`, bộ chấm chung, checkpoint/ngưỡng từ validation, kết quả test và latency có sẵn. |
| Cải tiến YOLO11n | Hoàn tất train và validation | Run tăng cường có 31 epoch, best epoch 19; chưa có test/latency riêng. |
| Đánh giá PS MART | Đang dở | 49 ảnh, 6 ảnh dương đã duyệt với 13 box và 3 ảnh âm; 40 ảnh chưa có nhãn chốt. Mã kệ/buổi chụp chưa xác nhận đầy đủ. |
| Demo web và API | Chưa triển khai | Không thấy FastAPI, giao diện tải ảnh, API inference hoặc kiểm thử ứng dụng trong mã hiện có. |
| Kệ đăng ký/planogram | Mới có mẫu | `templates/planogram.example.json`; chưa có cấu hình kệ thật và mã alignment/slot matching. Đây là luồng sau theo MASTER_PLAN hiện tại. |
| Gói nộp | Chưa hoàn tất | Có tài liệu kỹ thuật và sổ thực nghiệm; `deliverables/` chưa có báo cáo, slide hoặc video. |
| Quản lý phiên bản mã | Chưa có tại root | `git status` báo không phải repository; có `.gitignore` nhưng không có `.git` tại workspace. |

## Những kiểm tra thực hiện trong lượt đánh giá

- Chạy `run_detector_comparison --dataset public_v5 preflight`: exit code 0. Kiểm tra tệp khóa và nội dung gói, trọng số pretrained, interpreter và thư viện trong `.venv`, CUDA matrix/NMS và `pip check` đều đạt.
- Môi trường quan sát: Python 3.11.9, Torch 2.9.1+cu128, Torchvision 0.24.1+cu128, Ultralytics 8.4.40, RTX 4060 Laptop GPU, driver 616.87. Cache và temp do launcher báo nằm trong root.
- Thống kê trực tiếp manifest: không có SHA-256 hoặc `group_id` giao giữa train/validation/test. Train có 1.344 hash và 1.213 group ID; validation có 398 hash và 372 group ID; test có 171 hash và 167 group ID trong 181 tệp. Group ID là nhóm đã ghi, không chứng minh số cảnh độc lập thực sự.
- Chạy `compare_yolo_augmentation --run outputs/train/prompt6a_public_v5_yolo11n-light_20261211T113446Z_t05i9exd --json`: exit code 0. Hash checkpoint và cấu hình khớp, chỉ số validation tính từ dự đoán đã lưu khớp kết quả run.
- Kiểm kê mã, checkpoint và các thư mục ứng dụng/bàn giao. Không huấn luyện mới hoặc chạy suy luận test mới trong lượt đánh giá.

Các kiểm tra hash và nhóm đã ghi không thay thế việc rà mọi ảnh gần trùng hoặc xác nhận độ đầy đủ nhãn bằng người.

## Kết quả thực đo đã có

Ba detector ban đầu chạy 20, 26 và 26 epoch. Chấm cùng 181 tệp test, có 1.187 box nhãn; ngưỡng chọn bằng validation.

| Mô hình | mAP50 test | mAP50–95 test | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| SSDLite320–MobileNetV3 Large | 9,68% | 2,38% | 25,75% | 14,49% | 18,54% |
| YOLO11n | 37,03% | 12,89% | 57,44% | 30,58% | 39,91% |
| YOLO11s | 35,98% | 12,11% | 58,10% | 31,42% | 40,79% |

YOLO11n ban đầu có mAP50–95 và F1 cao nhất trên validation. YOLO11s có F1 test nhỉnh hơn trong lượt này; không dùng chênh lệch đó để chọn lại mô hình sau khi mở test. Đây là so sánh cấu hình hoàn chỉnh, với SSDLite 320×320 và YOLO 640; một seed chưa đủ kết luận ưu thế ổn định của một họ mô hình.

Median thời gian từ JPEG local tới box tọa độ ảnh gốc: SSDLite 19,83 ms, YOLO11n 10,36 ms và YOLO11s 10,43 ms trên cùng 40 ảnh validation. Các số này không gồm tải ảnh qua mạng và thao tác giao diện điện thoại, nên chưa là latency của ứng dụng.

Run YOLO11n tăng cường đã hoàn tất ngày 11/12, trong khi dòng đầu PROJECT_STATUS cũ vẫn ghi chờ chạy. Lượt đánh giá đã sửa trạng thái này. Trên cùng 398 ảnh validation:

| Chỉ số | Ban đầu | Tăng cường |
|---|---:|---:|
| mAP50–95 | 17,61% | 20,29% |
| Recall | 41,05% | 43,13% |
| F1 | 46,88% | 49,78% |
| Khung báo nhầm | 590 | 522 |
| Ảnh âm bị báo nhầm | 14/32 | 10/32 |
| Recall vùng hẹp | 29,74% | 31,09% |

Tăng mAP50–95 khoảng 2,67 điểm phần trăm và F1 khoảng 2,90 điểm phần trăm trước làm tròn. Lượt mới là ứng viên tốt hơn theo validation, nhưng chưa có bằng chứng cải thiện test hoặc PS MART.

## Điểm còn hạn chế

1. **Recall còn thấp.** YOLO11n ban đầu tìm đúng 363 và bỏ sót 824/1.187 vùng test ở ngưỡng đã khóa. Kết quả phù hợp với demo có người xác nhận, chưa đủ bằng chứng để vận hành giám sát tự động đáng tin cậy. Không có box không đồng nghĩa đủ hàng.
2. **Nhãn có nhiều mức rà soát.** Manifest giữ nguồn gốc nhãn, trong đó có 733 ảnh `retail_source_batch_approved` và 140 ảnh `source_bulk_approved`. Xác nhận theo lô không đồng nghĩa đã vẽ lại và kiểm tra đầy đủ từng vùng theo một quy tắc thống nhất. Không sửa bản khóa để cải thiện điểm; nếu sửa nhãn, tạo phiên bản mới.
3. **Test có bản trùng và ít ảnh âm.** 181 tệp tương ứng 171 hash; kết quả có thêm điểm trên ảnh đại diện SHA-256. Chỉ có 8 ảnh âm nên số báo nhầm trên ảnh âm chưa đại diện vững cho vận hành. 171 hash không đồng nghĩa 171 cảnh độc lập.
4. **Test đã được phân tích trước vòng cải tiến.** Sổ thực nghiệm có phân tích vùng hẹp/bỏ sót test trước lượt tăng cường. Lượt cải tiến dùng validation để chọn checkpoint/ngưỡng, nhưng không thể gọi test cũ là tập chưa từng được xem cho vòng cải tiến. Công bố lịch sử này; ưu tiên kiểm tra độc lập mới sau khi khóa cấu hình.
5. **Chưa có kiểm chứng tại PS MART.** 9/49 ảnh có nhãn chốt và 12 mục nhóm ứng viên không đủ để tuyên bố tổng quát sang cửa hàng hoặc chia local ngẫu nhiên. Tiếp tục giữ ảnh local riêng; xác nhận nhóm cảnh, buổi chụp và phạm vi quan sát trước đánh giá.
6. **Thiếu sản phẩm dùng được và kiểm thử.** `tests/`, `configs/`, `models/trained/` và `deliverables/` chưa có tệp nội dung ngoài tệp giữ thư mục. Checkpoint huấn luyện có trong `outputs/train/`; chưa có gói model triển khai. Cần kiểm thử API, tọa độ ROI, xác nhận/báo nhầm, ảnh lỗi và model-not-ready khi dựng demo.
7. **Tài liệu còn lớp lịch sử dễ gây nhầm.** MASTER_PLAN vẫn mô tả các phiên bản Policenta cũ ở một số điều kiện, trong khi Prompt 6A và kết quả hiện hành dùng `public_v5`. PROJECT_STATUS chứa nhiều số đếm của hàng đợi cũ. Khi bàn giao, trỏ rõ bản hiện hành và gắn nhãn các đoạn lịch sử; không diễn giải mọi số đếm cũ là trạng thái mới.

## Thứ tự công việc đề xuất

1. Chốt ứng viên demo và ngưỡng từ validation. YOLO11n tăng cường là ứng viên hiện có; lưu metadata và đường dẫn checkpoint, không cần thêm họ detector.
2. Thực hiện Prompt 6B: FastAPI và web responsive, tải ảnh/capture bằng file input, box thật, ROI đúng tọa độ, xác nhận/báo nhầm và các trạng thái lỗi. Đo luồng thực trên điện thoại.
3. Hoàn tất nhãn và nhóm PS MART để đánh giá riêng với cấu hình đã khóa. Nếu chưa đủ nhóm, báo như kiểm tra các ca tại cửa hàng và công bố phạm vi; không mặc định tạo `mixed_v1`.
4. Thực hiện Prompt 7: báo cáo, slide, video, ví dụ đúng/sai, nguồn từng chỉ số và hướng dẫn chạy lại. Chuẩn bị quản lý phiên bản mã và gói checkpoint có metadata.
5. Chỉ triển khai nêu tên sản phẩm sau khi có planogram thật, ảnh tham chiếu và alignment đã kiểm thử. MVP phát hiện ảnh mới theo MASTER_PLAN hiện tại có thể hoàn thành trước luồng này.

Đây là đề xuất bước tiếp theo, không phải các chức năng đã triển khai. Chưa đủ bằng chứng để cam kết thời gian hoàn thành toàn bộ; phần nhãn local và nghiệm thu trên điện thoại còn phụ thuộc dữ liệu/thao tác thực tế.

## Bằng chứng chính

- [Kế hoạch và tiêu chí](MASTER_PLAN.md), [Prompt 6A/6B/7](CODEX_PROMPTS.md), [sổ thực nghiệm](EXPERIMENTS.md).
- [Hồ sơ public_v5](../data/processed/public_v5/dataset_card.md), [manifest](../data/processed/public_v5/manifest.csv), [tệp khóa](../data/processed/public_v5/lock.json).
- [Kết quả test ban đầu](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/test/results.json), [latency](../outputs/train/prompt6a_public_v5_train_20261211T005618Z_8lhlllxe/latency_wf89f7rn/results.json).
- [Validation tăng cường](../outputs/train/prompt6a_public_v5_yolo11n-light_20261211T113446Z_t05i9exd/validation_results.json), [checkpoint và ngưỡng](../outputs/train/prompt6a_public_v5_yolo11n-light_20261211T113446Z_t05i9exd/yolo11n/selection.json).
- [Hàng đợi PS MART](../data/working/label_review/psmart_review_001/review_queue.csv), [quy tắc và tiến độ local](../data/working/label_review/psmart_review_001/labeling_rules.md).
