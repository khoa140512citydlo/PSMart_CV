# Đánh giá lại chất lượng dữ liệu public_v5

Ngày 12/12/2026. `public_v5` đủ sạch về tệp và cấu trúc để tái lập vòng so sánh detector. Nhãn chưa đủ nhất quán để coi là chuẩn đánh giá cuối cho ảnh cửa hàng. Có bằng chứng trực tiếp rằng một phần lỗi đo đến từ nhãn test. Dữ liệu huấn luyện là vấn đề cần ưu tiên kiểm chứng, chưa có đối chứng để kết luận đây là nguyên nhân chính làm mô hình học kém.

## Phạm vi kiểm tra

- Trình xác minh bản khóa chạy đạt. Lượt kiểm tra độc lập mở đủ 1.923 ảnh và đối chiếu kích thước, hướng EXIF, SHA-256 của ảnh và nhãn, nội dung tệp nhãn với manifest. Không có lỗi ở các phép kiểm tra này.
- Không thấy giao tập theo SHA-256 hoặc `group_id` đã ghi. Test có 10 cặp trùng byte với bộ khung giống nhau. Điểm hiện có được báo trên cả 181 tệp và 171 ảnh đại diện. Kiểm tra khóa chưa loại trừ các góc khác nhau của cùng kệ hoặc ảnh ghép có mảnh chung. [Kết quả kỹ thuật](../outputs/audits/public_v5_quality_20261212/technical.json)
- Xem 33 ảnh công khai. Từ mỗi tổ hợp nguồn và split lấy 3 ảnh với seed 421, sau khi lọc bản lặp SHA-256, rồi bổ sung 6 ảnh âm tính Policenta và Retail. Xem ảnh ẩn nhãn trước rồi đối chiếu khung hiện có. Mẫu nhỏ chia đều theo tầng giúp tìm kiểu lỗi, chưa đủ để ước lượng tỷ lệ sai nhãn toàn bộ. [Danh mục mẫu](../outputs/audits/public_v5_quality_20261212/sample.csv) · [Ghi chú trước khi mở nhãn](../outputs/audits/public_v5_quality_20261212/blind_observations.md)

## Ca nhìn thấy trên ảnh

| Mã | Tập và nguồn | Quan sát |
|---|---|---|
| Q26 / RT896 | Test, Retail | Khoảng trống trên mặt kệ giữa cụm Pepsi xanh và cụm chai xanh lá ở tầng áp chót chưa có khung nhãn. YOLO11n đã khoanh vùng này với điểm 0,536. Khung có IoU tối đa 0,002 với các nhãn hiện có và khoảng 0,628 với biên ước lượng trong lượt rà. |
| Q25 / RT889 | Test, Retail | Các khung 3–5 chạy dọc cạnh trước tầng đáy, có phần viền kệ hoặc tem giá. Cần xác nhận biên và có vị trí bày thật ở đây hay không. |
| Q17 / RT847 | Validation, Retail | Khung 1–2 nằm phần lớn phía trên hàng ở tầng trên cùng. Cần căn cứ mặt đỡ và bố cục hàng để phân biệt vị trí trưng bày trống với hở tự nhiên. |
| Q02 | Train, Policenta | Khung 2 và 4 nằm trên các cụm hàng thấp. Cần xác định có dự kiến bày lớp hàng trên ở đây hay chỉ là hở tự nhiên. |
| Q18 / RT858 | Validation, Retail | Có chai tối và phản sáng trong vùng một số khung hẹp. Khó xác nhận biên và khả năng quan sát chỉ từ ảnh này. |
| Q12, Q14, Q26 | Validation/test, nhiều nguồn | Cũng có vùng trống dễ đọc và được khoanh đúng, như cuối tầng dưới của Q12, khoảng rộng bên cạnh hộp xanh của Q14 và khe trắng ở tầng thứ hai của Q26. |

Phép tính minh họa riêng Q26 với ngưỡng đã khóa cho 2 TP, 2 FP, 1 FN theo nhãn hiện có. Khi thêm vùng nháp vào bản sao trong bộ nhớ, giữ nguyên dự đoán, bộ chấm cho 3 TP, 1 FP, 1 FN. Biên vùng mới là ước lượng của Codex. Ví dụ này chứng minh nhãn thiếu có thể đổi cách chấm một dự đoán, chưa đủ để ngoại suy mức thay đổi mAP toàn bộ. [Ảnh gốc RT896](../data/processed/public_v5/images/test/d1a97b4a1743c3096567d511.jpg) · [Bảng ảnh Q25–Q30](../outputs/audits/public_v5_quality_20261212/labels_05.png) · [Tọa độ và phép tính](../outputs/audits/public_v5_quality_20261212/case_rt896.json)

Bảng nhãn bổ sung gồm [Q01–Q06](../outputs/audits/public_v5_quality_20261212/labels_01.png), [Q07–Q12](../outputs/audits/public_v5_quality_20261212/labels_02.png), [Q13–Q18](../outputs/audits/public_v5_quality_20261212/labels_03.png), [Q19–Q24](../outputs/audits/public_v5_quality_20261212/labels_04.png) và [Q31–Q33](../outputs/audits/public_v5_quality_20261212/labels_06.png).

## Vấn đề có khả năng ảnh hưởng đến mô hình

1. **Quy tắc nhãn nguồn và định nghĩa dự án chưa được kiểm chứng đồng nhất.** 2.109/5.667 khung train, tức 37,2%, lấy từ đề xuất Retail từng xếp nhóm 6 và được đưa vào theo quyết định dùng nhãn nguồn theo lô. Nhóm 6 đánh dấu cần xem thêm, chưa xác nhận các khung đó sai. Nhãn thiếu vừa có thể dạy detector coi vùng trống là nền trong train, vừa có thể biến một dự đoán thành FP khi chấm. Cần rà cả khung có sẵn lẫn vùng chưa khoanh. [Nguồn gốc từng khung](../data/processed/public_v4/retail_boxes.csv) · [Quy tắc gộp](../src/psmart/build_public_v4.py#L26)
2. **Khe hẹp và ảnh đã resize.** Policenta chiếm 682/1.344 ảnh train, tất cả là 416 × 416 px. Có 767/1.187 khung test hẹp dưới 32 px khi quy ảnh về 640. YOLO11n đạt Recall 19,8% trên nhóm này và 50,2% ở nhóm còn lại. Chênh lệch chưa cô lập độ phân giải ảnh, mức nhất quán nhãn hoặc khả năng học của detector. [Phân tích detector](DETECTOR_DIAGNOSTICS_20261212.md)
3. **Độ đại diện cho ảnh cửa hàng còn hạn chế.** 7/9 ảnh FYP của mẫu trực quan là ảnh ghép, gồm cả 3 mẫu test FYP. Tỷ lệ này chỉ thuộc mẫu. Trên toàn bộ FYP theo ảnh đại diện SHA-256, ảnh có ba kênh màu hoàn toàn giống nhau chiếm 10/67 train, 3/17 validation và 8/40 test. Toàn bộ 67 ảnh FYP train thuộc một nhóm đã ghi trong manifest và không có ảnh âm. Toàn train có 88 ảnh âm, test có 8. Chưa có tập test PS MART đủ nhãn và nhóm để đánh giá trên ảnh chụp thực tế tại cửa hàng. [Thống kê ảnh và nhóm](../outputs/audits/public_v5_quality_20261212/technical.json) · [Thống kê ảnh xám](../outputs/audits/public_v5_quality_20261212/scene_checks.json)

Q19, Q27 và Q29 có bố cục sản phẩm trông tương tự, gồm ảnh train và test. So đặc trưng SIFT ở 640 px và lọc RANSAC chỉ giữ 7–8 điểm cho từng cặp, gần mức 6–7 ở các cặp so sánh với Q25. Bằng chứng chưa đủ để kết luận cùng kệ hoặc rò rỉ split. [Kết quả đối chiếu](../outputs/audits/public_v5_quality_20261212/scene_checks.json)

## Phép kiểm tra để phân biệt nguyên nhân

Trước hết, chốt một lô validation được rà toàn ảnh theo cùng quy tắc. Lô cần phủ khe hẹp, ảnh có nhãn nguồn chưa rõ và ảnh âm tính khó. Chấm cùng bộ dự đoán trên nhãn cũ và nhãn đã rà để định lượng ảnh hưởng của nhãn đánh giá. Tiếp theo, so hai run YOLO11n 640 có cùng ảnh, split, khởi tạo, augmentation và seed, thay phiên bản nhãn train làm biến thử nghiệm. Chấm hai run trên cùng lô validation đã chốt. Đây là hai phép đo riêng cho ảnh hưởng lên điểm và ảnh hưởng lên quá trình học. Các tệp dữ liệu khóa và kết quả chính thức được giữ theo phiên bản hiện hành.
