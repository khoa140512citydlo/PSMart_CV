# Prompt triển khai Policenta V3.1 · Tối ưu huấn luyện và kiểm chứng trên bốn mô hình

Khi được giao **thực hiện** prompt này, hãy trực tiếp viết mã, chạy kiểm thử, huấn luyện, phân tích và kiểm tra website theo thứ tự dưới đây. Nếu yêu cầu hiện tại chỉ là soạn, đọc hoặc đánh giá prompt thì dừng ở tài liệu. Giao tiếp bằng tiếng Việt. Tách rõ số đo đã có, giả thuyết, kết quả mới và việc còn thiếu.

**Câu hỏi nghiên cứu** — Trên cùng bộ Policenta V3, thay đổi cách lấy mẫu, lịch học hoặc biến đổi ảnh có cải thiện mAP50–95 và khả năng tìm đúng G1 hẹp ở cùng mức báo nhầm hay không? Cải tiến nào còn hiệu quả khi đổi seed và khi chuyển sang mô hình khác?

V3.1 là **phiên bản quy trình huấn luyện**. Dữ liệu vẫn là `policenta_void_3class_v3`. Chỉ dùng Policenta v15. So sánh SSDLite320–MobileNetV3 Large, YOLO11n, YOLO11s và YOLO26n. Không thêm mô hình, ảnh PS MART, FYP, Retail, Shelf Object hay nguồn khác.

## 1. Kiểm tra đầu vào và bảo vệ V2, V3

Đọc [AGENTS.md](../AGENTS.md), [quy định lưu trữ](WINDOWS_STORAGE.md), [sổ lệnh V3](POLICENTA_V3_RUNBOOK.md), [dữ liệu](POLICENTA_V3_DATA.md), [thử nghiệm A–D](POLICENTA_V3_TRIALS.md), [kết quả V3](POLICENTA_V3_RESULTS.md), [kiểm toán code huấn luyện](../outputs/audits/review_train_v3_v7jeeee8/report.md), [giao thức V3](../src/psmart/v3_protocol.py) và [web](WEB_DEMO.md). Dùng [prompt V3](PROMPT_POLICENTA_V3.md) để tra cứu lịch sử. Không chạy lại bước tạo dữ liệu hoặc rà nhãn của prompt cũ.

- Xác minh gốc dự án thực tế trên ổ D, dùng `.venv`, [launcher](../scripts/project-python.ps1) và bootstrap trước thư viện nặng. Giữ cache, tệp tạm, trọng số và đầu ra trong workspace. Ghi Python, gói, CUDA, GPU, VRAM, dung lượng trống và SHA-256 trọng số khởi tạo. Chạy kiểm thử hiện có để lưu mốc trước sửa.
- Đối chiếu SHA-256 [lock.json](../data/processed/policenta_void_3class_v3/lock.json) với `b4ebd0edea08afa3117ca7992d6f3fdd2c4e8fd9820664c3a2495b6066b0225b` và [pretest_seal.json](../outputs/experiments/policenta_v3_01/pretest_seal.json) với `2094cdd290254417fc4667396c7ebb7ffc73f098b1a30a5cbf9eb04eb2d34704`. Kiểm tra cả các tệp được tham chiếu, manifest, vùng bỏ qua, mã nguồn và checkpoint theo hồ sơ. Trước khi sửa, lập danh mục mã băm bằng chứng V2/V3 để so lại sau cùng.
- Giữ nguyên mã đã khóa, dữ liệu, registry, log, checkpoint, báo cáo và đường chạy V2/V3. Đặc biệt bảo toàn `detection_metrics.py`, `v3_policy.py`, `v3_protocol.py`, `run_detector_comparison.py`, các module train, loader, loss và chẩn đoán cũ. Tạo module riêng, ví dụ `src/psmart/v31/`, gọi lại phần chỉ đọc đã kiểm chứng. Không sửa tệp được băm rồi cập nhật lại khóa cũ.
- Tạo registry riêng `outputs/experiments/policenta_v31_<id>/`, run riêng `outputs/train/v31_<run_id>/` và báo cáo phiên bản mới. Mỗi lần chạy có ID duy nhất. Nếu phát hiện sai khóa, chặn các bước phụ thuộc, báo tệp sai và tiếp tục công việc độc lập. Không tự tạo lại bản khóa đầu vào.

## 2. Xác nhận dữ liệu đến tận đầu vào mô hình

**Tuyệt đối không tự thêm Void.** Không đổi lớp, chia, gộp, dịch, sửa biên hay tự xác nhận ảnh âm. Giữ từng cặp `(image_id, source_line)`, hình học, trạng thái và split hiện có. Chỉ biến đổi bản sao trong bộ nhớ khi train. Nếu phát hiện vấn đề nhãn, ghi mã ảnh, dòng, lý do và bằng chứng vào báo cáo riêng.

| Tập | Ảnh trong manifest | Ảnh dùng học hoặc chấm | Số khung được tính |
|---|---:|---:|---:|
| Train | 682 | 612 | 2.983 |
| Validation | 197 | 179 | 817 |
| Test | 112 | 106 | 533 |

- Xác minh tổng 1.045 ảnh, khóa nhóm và danh sách 54 ảnh liên quan test đã cách ly. Kiểm tra trùng ID, hash, `group_id` và `sampling_group` giữa các tập. Trong giai đoạn phát triển chỉ kiểm tra tính toàn vẹn test qua hồ sơ khóa. Không xem lỗi từng ảnh, chạy suy luận hay chọn cấu hình bằng test.
- Giữ G1 Trống thật, G2 Hở giữa, G3 Hở trên với ID công khai 0/1/2. Chỉ G1 gợi ý kiểm tra kệ. Train có 1.755/145/1.083 khung tương ứng. Không đưa 70 ảnh train bị bỏ qua toàn bộ vào sampler chính. Giữ vùng ignore trên ảnh còn nhãn. Không coi ảnh bị bỏ qua là ảnh nền.
- So khớp ảnh RGB, thứ tự, ID lớp kể cả ID nền của SSD, bbox và vùng ignore sau biến đổi, trước tiền xử lý riêng của mô hình. Kiểm tra phép đổi ngược về tọa độ gốc. Kiểm tra cả hai nhánh loss của YOLO26n và bộ ghép anchor của SSD.
- Khóa cách xác định khe hẹp theo V3. Cạnh ngắn của khung tham chiếu dưới 32 px sau khi quy cạnh dài ảnh về 640 px. Giữ cùng tiêu chí ngay cả khi thay kích thước đầu vào. Xác minh 864 G1 hẹp và 145 G2 hẹp trong train, 216 G1 hẹp trong validation.

## 3. Sửa ba rủi ro trong mã mới và kiểm thử hồi quy

1. Khi không có dự đoán hợp lệ, Precision tổng, từng lớp và phần định vị trả `null` kèm lý do. Có nhãn thật nhưng không tìm thấy thì Recall bằng 0. Phân biệt trường hợp không có nhãn, toàn bộ bị bỏ qua và khung bị lọc. Không biến giá trị thiếu thành điểm 0 trên web hoặc biểu đồ.
2. Băm đầy đủ mã ảnh hưởng đến huấn luyện, suy luận và chấm điểm, gồm `smoke_ssdlite.py`, bootstrap, cấu hình, sampler, loader, loss, evaluator, checkpoint và phiên bản thư viện. Kiểm thử việc từ chối khi sai hash bằng bản sao tạm.
3. Ghi dự đoán và trạng thái hoàn tất một cách nguyên tử. Khi tiếp tục, xác minh hash tệp, mô hình, checkpoint, tập ảnh, cấu hình và mã nguồn. Với train/validation, nếu thiếu bằng chứng hãy tạo kết quả mới ở đường dẫn mới. Với test, giữ lịch sử lần đã mở và chỉ phục hồi phần dở có thể chứng minh nguồn gốc.

Trước khi train, chấm lại **dự đoán validation đã lưu** của bốn mô hình bằng bộ chấm V3.1. Đối chiếu số khung, TP/FP/FN, mAP, ngưỡng và quy tắc ignore với JSON gốc ở độ chính xác đầy đủ. Yêu cầu số đếm khớp, công bố dung sai số thực. Ví dụ YOLO11n có 460 TP, 412 FP, 357 FN, mAP50–95 khoảng 16,41% và F1 micro 54,47% tại ngưỡng khoảng 0,229903. Không dùng ngưỡng đã làm tròn để chấm.

Bổ sung test cho ghép một-một, dự đoán trùng, giao vùng ignore, biên 32 px, lỗi tọa độ, tính lặp lại theo seed, sai hash, mất điện giữa lần ghi, truy cập test sớm và chấm test lặp. Chạy smoke có forward, backward, cập nhật, lưu và nạp lại checkpoint cho cả bốn mô hình. Kiểm tra loss, gradient, LR hữu hạn, mức dùng VRAM và số cập nhật thật. Chặn train dài nếu có lỗi ảnh hưởng kết quả.

## 4. Đăng ký trước kế hoạch và tái lập mốc E0

Dùng mặc định các tham số và tiêu chí đề xuất dưới đây. Ghi `plan.json` bất biến trước lượt dài đầu tiên. Chốt các nhánh, tham số cụ thể, thứ tự, seed, quy tắc xếp hạng, cách xử lý hòa, điều kiện dừng, ngân sách bước, giới hạn tài nguyên và điều kiện sử dụng test. Ước lượng thời gian và dung lượng theo smoke và log V3, cập nhật ước lượng từ E0. Chạy tuần tự trên một GPU. Có lệnh xem kế hoạch, trạng thái, tiếp tục giữa các run và kiểm tra bằng chứng. Ghi lỗi, kể cả OOM. Nếu phải chỉnh cấu hình vì tài nguyên, đăng ký nhánh mới có lý do trước khi chạy.

**E0** — Train lại YOLO11n từ đúng trọng số pretrained gốc, seed 42, chính sách D, 640 px, FP32, batch 4, AdamW, LR đầu 0,001, lịch giảm của V3, không warmup, tối đa 30 epoch, patience 15. Kiểm tra tham số thực tế từ log và mã nguồn, kể cả giá trị mặc định của thư viện. Mỗi epoch có 612 lượt và 153 cập nhật, đủ 30 epoch là 4.590 cập nhật. Kiểm tra LR từng nhóm, tích lũy gradient, EMA, số batch bỏ qua, thứ tự ảnh, tham số biến đổi và hash đầu vào.

Đối chiếu E0 với V3 seed 42. Phân biệt sai khác do huấn luyện lại với lỗi bộ chấm trên cùng dự đoán. Nếu sai khác bất thường, tìm nguyên nhân trước khi mở rộng. Dùng E0 mới làm đối chứng trực tiếp. Mỗi nhánh bắt đầu từ cùng điểm khởi tạo theo mô hình và seed, không học tiếp từ E0.

## 5. Thử nghiệm có đối chứng trên YOLO11n

Chạy từng thay đổi so với E0 ở seed 42. Giữ các yếu tố khác cố định, kể cả thứ tự mẫu và biến đổi khi không phải yếu tố đang thử. Tách nguồn ngẫu nhiên lấy mẫu, biến đổi và khởi tạo. Với so sánh cùng ngân sách, ghi số cập nhật thực và điểm tại mốc chung nếu dừng sớm.

| Mã | Thay đổi so với E0 | Cần kiểm chứng |
|---|---|---|
| E1 | Chính sách C của V3, duyệt 612 ảnh đúng một lần mỗi epoch và giữ biến đổi nhẹ | Độ bao phủ so với D, số lượt G2, số ảnh và nhóm khác nhau, Recall G1 hẹp, AP G2 |
| E2a | Thêm warmup 3 epoch, giữ lịch giảm sau warmup | Đường LR thực, độ ổn định loss và số lần cập nhật. Kiểm soát LR riêng của bias, momentum và tích lũy ngầm |
| E2b | Dùng cosine thay lịch giảm gốc, giữ không warmup và cùng LR đầu/cuối | Tốc độ hội tụ và điểm validation. Khi ghép với warmup phải đo lại |
| E3 | Giữ phép biến đổi đầu của D. Nếu bị từ chối, thử lại hai lần nếu cần, lần lượt giảm một nửa và ba phần tư độ lệch góc, tịnh tiến và tỷ lệ so với phép đồng nhất rồi dùng ảnh gốc | So số lần quay lại ảnh gốc với mốc 5.140/18.360, tính riêng G2. Không mất bất cứ khung hoặc vùng ignore nào |
| E4 | Thử gấp đôi weight decay hiệu dụng của E0 trên các nhóm đang áp dụng decay, giữ 30 epoch | So train gốc và validation, ưu tiên điểm validation. Không đánh giá cao mô hình chỉ vì cả hai điểm cùng thấp |
| E5 | Nhân trọng số thành phần phân loại dương G2 với hệ số cố định 1,5, giữ hệ số 1 cho phần còn lại | Kiểm thử trọng số 1 tái tạo loss gốc, kiểm tra gradient, chuẩn hóa và ignore. Đo đánh đổi giữa G1, G2, G3 |
| E6 | Giữ 640 px, đặt hệ số scale tối thiểu 1,0 cho ảnh chứa khung hẹp, áp dụng cùng hình học cho cả ảnh và vùng ignore | Đo Recall G1 hẹp, G1 rộng, G2 và số báo nhầm. Ghi phân bố kích thước khung sau biến đổi |
| E7 | Ghép các thay đổi có tín hiệu tốt theo quy tắc bước 6 | Đo lại toàn bộ cấu hình. Không cộng các mức tăng riêng lẻ để suy ra kết quả |

- Không lấy lặp thêm G2 trong E1. Nếu muốn rải ảnh có G2 đều hơn giữa các batch, thử riêng với cùng 612 ảnh. Không đồng thời đổi sampler và loss khi đo tác dụng riêng.
- Mọi biến đổi chỉ dùng trên train. Kiểm tra đủ bốn góc, vùng hợp lệ, khung nhỏ và ngưỡng cắt tối đa 10% diện tích từng khung như V3. Lưu ảnh trước/sau cho ca sát mép, G1 hẹp, G2, G3 và ignore. Xem trực tiếp ảnh mẫu. Tránh biến đổi kép trong thư viện. Tắt Mosaic, MixUp, Copy-Paste và tạo Void tổng hợp.
- Các thử nghiệm mở rộng gồm nhiễu hoặc mờ nhẹ, LR đầu khác, batch hiệu dụng lớn hơn, focal loss, 60 epoch hoặc 768/832 px. Chỉ mở nhánh có giả thuyết cụ thể từ train/validation và đủ tài nguyên. So từng yếu tố với đối chứng phù hợp, báo chi phí riêng. Ưu tiên 30 epoch và 640 px cho bảng chính. Không mặc định tăng lên 100 epoch hoặc 960 px.

## 6. Chọn cấu hình và đo độ ổn định

- Chọn checkpoint bằng mAP50–95 validation. Nạp lại checkpoint để lấy điểm báo cáo. Tính AP từ danh sách ứng viên trước lọc ngưỡng vận hành. Giữ bộ ghép, quy tắc ignore, IoU và giới hạn dự đoán của V3. Ghi riêng Precision/Recall ở ngưỡng lấy ứng viên 0,001 của YOLO.
- **Bảng chính** dùng ngưỡng chung cho ba lớp của từng run, tối đa F1 micro trên validation tại IoU 0,50, hòa chọn ngưỡng cao hơn. Xếp theo mAP50–95, sau đó Recall G1 hẹp, ít FP G1 hơn, cuối cùng thứ tự đã đăng ký. Dùng giá trị chưa làm tròn.
- **Bảng cảnh báo G1** so Recall G1 và G1 hẹp tại cùng ngân sách tối đa 184 FP G1 trên 179 ảnh validation, lấy từ mốc YOLO11n V3. Chọn ngưỡng G1 tối đa Recall G1 trong giới hạn, hòa ưu tiên Recall hẹp, ít FP hơn rồi ngưỡng cao hơn. Báo cả FP thực và FP/ảnh. Đây là mốc so sánh nghiên cứu. Chưa có yêu cầu thực địa về mức báo nhầm chấp nhận được.
- Đánh giá ngưỡng riêng từng lớp như phân tích phụ. Chia validation thành 5 phần cố định theo `sampling_group` hoặc `group_id` khi thiếu. Chọn ngưỡng trên 4 phần và đo phần còn lại, luân phiên, gộp số đếm. Nếu áp dụng ngân sách G1 thì quy theo số ảnh dùng chọn ngưỡng. Ghi rõ checkpoint đã dùng validation. Đây là kiểm tra độ nhạy của ngưỡng trên dự đoán lưu sẵn.
- **Sàng lọc** các thay đổi có mAP50–95 cao hơn E0 và Recall G1 hẹp tại ngân sách báo nhầm không thấp hơn E0 cùng seed. Nếu có từ hai thay đổi phù hợp thì chạy E7. Chọn ứng viên cao nhất trong các nhánh đạt điều kiện, kể cả E7 nếu đạt. Nếu không có, chọn nhánh đơn đứng đầu để kiểm chứng, ghi rõ chưa vượt E0.
- **Kiểm chứng theo cặp** E0 và ứng viên trên seed 42, 43, 44. Dùng lại run hợp lệ của seed 42. Báo từng seed, trung bình, độ lệch chuẩn mẫu và chênh lệch theo cặp. Chỉ đề xuất thay E0 nếu mAP50–95 trung bình tăng, ít nhất 2/3 cặp tăng và Recall G1 hẹp trung bình tại ngân sách trên không giảm. Nêu riêng mọi đánh đổi G1 tổng, G2 và F1. Ba seed chưa đủ khẳng định chắc chắn một chênh lệch nhỏ.
- Nếu không đạt, giữ E0 làm cấu hình tham chiếu và công bố kết quả âm. Không thử thêm tùy ý để đạt điểm mong muốn. Không áp chỉ tiêu test làm điều kiện chọn.

## 7. So sánh bốn mô hình và khóa trước test

- Khóa công thức chung sau bước 6. Tạo bảng chính đủ bốn mô hình ở seed 42 để đối chiếu trực tiếp với V3. So cả E0 và công thức được chọn trên validation cho từng mô hình nếu khác nhau, để biết cải tiến có chuyển được sang kiến trúc khác. Dùng lại run V3.1 khi trùng hoàn toàn và có đủ bằng chứng. Nếu giữ E0, chỉ cần một lượt cho mỗi mô hình. Không ghép số trung bình của YOLO11n với điểm một seed của mô hình khác. Nếu mở rộng bảng chính sang 43/44 phải đủ cả bốn.
- Giữ cùng dataset, seed, thứ tự ảnh, biến đổi trước tiền xử lý, batch, độ chính xác số, ngân sách, bộ chấm và quy tắc chọn. Đối chiếu log từng epoch chung. SSD dùng 320 px, ba YOLO dùng 640 px. Giữ pretrained tương ứng, xử lý nền, thống kê BatchNorm, NMS của YOLO11 và đầu ra end-to-end của YOLO26n đúng theo cấu hình. Công bố khác biệt LR, scheduler, loss, cách ghép đối tượng, kích thước và chi phí. Diễn giải là so sánh các cấu hình detector hoàn chỉnh.
- Với thay đổi riêng cho YOLO, chỉ đưa vào công thức chung nếu có cách áp dụng tương đương đã kiểm chứng cho cả bốn. Nếu không, báo riêng và kiểm chứng lại ứng viên dùng chung theo bước 6 trước khi chọn. Không áp thẳng LR của YOLO cho SSD. Không chọn cấu hình riêng cho từng mô hình sau khi nhìn test.
- Đăng ký bốn checkpoint cuối **seed 42**, toàn bộ hash, ngưỡng, quy tắc suy luận, tập ảnh, phiên bản bộ chấm, mô hình demo được chọn bằng validation và kế hoạch báo cáo trong bản khóa mới. Kiểm thử từ chối mở test khi thiếu bất kỳ mô hình nào, hash sai hoặc test đã dùng. Các lượt smoke, sàng lọc và seed phụ chỉ dùng train/validation. Chỉ bốn checkpoint đã đăng ký trong bản khóa cuối được phép vào lượt chấm chính.
- Chấm một lượt cho mỗi checkpoint chính đã khóa. Nếu cùng checkpoint và giao thức đã có kết quả test hợp lệ, tham chiếu kết quả cũ có xác minh thay vì chạy lại. Từ đó chỉ phân tích dự đoán đã lưu. Không điều chỉnh ngưỡng, đổi mô hình, sửa nhãn hay train lại dựa trên test. Tập test này từng dùng trong V2 và V3, phải nêu giới hạn khi diễn giải.

## 8. Phân tích kết quả và cập nhật website

- Xuất JSON, CSV và biểu đồ cho train loss, validation loss khi có phép đo tương thích, LR, mAP theo epoch, chênh train–validation, PR, F1 theo confidence, ma trận nhầm lẫn có nền, AP và P/R/F1 từng lớp, TP/FP/FN, Recall theo kích thước, độ phân tán theo seed, đóng góp từng thử nghiệm và mAP theo độ trễ. Đánh giá train trên ảnh gốc đủ điều kiện đúng một lượt, không augmentation, dùng ngưỡng validation. Chỉ vẽ đường học ở các epoch thực sự đo. Ghi rõ chỉ số thiếu và lý do.
- Đo thời gian mô hình và toàn bộ xử lý mỗi ảnh riêng, cùng máy, batch 1, cùng thứ tự, warmup, đồng bộ CUDA, số lần đo, trung vị và p95. Ghi VRAM đỉnh, kích thước checkpoint, thời gian train, bước thực tế và epoch tốt nhất.
- Tách lỗi định vị, sai lớp, trùng khung, báo nhầm trên nền, dự đoán đúng bị ngưỡng loại và bỏ sót hoàn toàn. Định nghĩa thứ tự ghép, ngưỡng IoU, mẫu số và cách tránh đếm đôi. Đối chiếu tổng với bộ chấm. Có ví dụ ảnh kèm nhãn gốc, dự đoán, độ tin cậy và IoU. Không diễn giải mAP như tỷ lệ ảnh đúng hoặc suy ra nguyên nhân do dữ liệu chỉ từ điểm thấp.
- Bổ sung lựa chọn V3/V3.1 trên web, giữ lối truy cập phiên bản cũ. Liên kết đúng checkpoint, ngưỡng và số liệu từng phiên bản. Cho phép tải ảnh, thử ảnh mẫu và đối chiếu bốn mô hình. Bảng baseline cần giải thích SSDLite là mốc giữa các mô hình, E0 là mốc cải tiến huấn luyện. Tách validation, test, từng seed và trung bình. Hiển thị chênh lệch theo điểm phần trăm, số khung và đánh đổi giữa báo nhầm với bỏ sót.
- Chỉ G1 gợi ý kiểm tra kệ. Không suy ra hết tồn kho, sai SKU hay kệ đầy từ việc thiếu dự đoán. Nếu thiếu checkpoint, báo chưa sẵn sàng. Giữ V3 mặc định khi V3.1 chưa có bằng chứng cải thiện trên validation. Chạy kiểm thử API và kiểm tra thực tế bằng trình duyệt trên bố cục máy tính lẫn điện thoại, lưu ảnh minh chứng. Không gửi ảnh ra dịch vụ ngoài.

## 9. Nghiệm thu và bàn giao

1. Chạy lại kiểm thử cũ và mới. Báo số đạt, lỗi, bỏ qua, sửa lỗi thuộc phạm vi rồi kiểm tra lại. Xác minh lại toàn bộ hash V2/V3 đã kiểm kê, đảm bảo web cũ vẫn hoạt động.
2. Bàn giao mã nguồn, cấu hình, file đăng ký, log từng run, bảng lựa chọn và lý do loại, bằng chứng khóa, dự đoán và báo cáo. Tạo `docs/POLICENTA_V31_RUNBOOK.md`, `docs/POLICENTA_V31_TRIALS.md`, `docs/POLICENTA_V31_RESULTS.md`. Cập nhật README và sổ thực nghiệm bằng liên kết mới, giữ nguyên hồ sơ lịch sử.
3. Ghi lệnh PowerShell đã kiểm chứng cho từng bước, cả cách tiếp tục sau gián đoạn và mở web. Không yêu cầu dán đường dẫn run thủ công khi registry đã biết run hợp lệ. Nếu có trở ngại kỹ thuật, lưu tiến độ, mô tả chính xác bước còn thiếu, tiếp tục các phần độc lập. Không báo hoàn tất khi còn đang chạy.
4. Kết luận bằng số liệu thực tế. Thay đổi nào có ích, mức tăng giảm bao nhiêu, có lặp lại giữa seed và mô hình không, G1 hẹp và G2 còn yếu ở đâu, nên dùng bản nào để bảo vệ đồ án và vì sao? Nêu rõ chưa có ảnh âm toàn cảnh được xác nhận để ước lượng báo nhầm trên kệ hoàn toàn không có mục tiêu.

**Nghiệm thu dựa trên tính đúng, khả năng tái lập và sự trung thực của so sánh.** Kết quả giữ nguyên hoặc giảm vẫn có giá trị khi có đối chứng và bằng chứng đầy đủ.
