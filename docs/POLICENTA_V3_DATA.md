# Policenta V3 · Đối chiếu dữ liệu ngày 13/12/2026

[Tra từng ảnh](../data/processed/policenta_void_3class_v3/tra_cuu.html) · [Sổ 7.057 dòng](../data/processed/policenta_void_3class_v3/nhan_theo_void.csv) · [Tệp khóa](../data/processed/policenta_void_3class_v3/lock.json) · [Đầu vào V2](../data/processed/policenta_void_g1_g5_v2/dataset_card.md)

## Phạm vi và quy tắc

Nguồn duy nhất là [Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15), CC BY 4.0 theo bản xuất. Tệp thật có 727 ảnh train, 206 validation và 112 test ban đầu. Bản đồ án kế thừa cách tách nhóm tùy chỉnh V2. Test từng được sử dụng trong V2 nên có giới hạn khi diễn giải như dữ liệu hoàn toàn mới.

Khóa SHA-256 của V3 là `b4ebd0edea08afa3117ca7992d6f3fdd2c4e8fd9820664c3a2495b6066b0225b`. Chỉ phân loại lại từng Void có sẵn bằng khóa (image_id, source_line). Giữ ảnh 416 × 416, toàn bộ chuỗi dòng và hình học, dùng khung bao của 5 đa giác khi xuất YOLO. Tên lớp nguồn là Void, mã 0. Mã phân loại bên dưới do dự án bổ sung.

| ID YOLO và API | Loại | Ví dụ cách đọc |
|---|---|---|
| 0 | G1 Trống thật | [P742](../data/processed/policenta_void_3class_v3/tra_cuu.html#P742) dòng 1–2 có vách hoặc ray của ô trống. Đây là lớp duy nhất có cảnh báo kiểm tra. |
| 1 | G2 Hở giữa | [P251](../data/processed/policenta_void_3class_v3/tra_cuu.html#P251) dòng 1 giữa hai cụm bao bì, khoảng ngang tự nhiên. |
| 2 | G3 Hở trên | [P203](../data/processed/policenta_void_3class_v3/tra_cuu.html#P203) dòng 1 chừa khoảng phía trên hàng hiện diện. |

[Quy tắc V3.1](../data/processed/policenta_void_3class_v3/rules.md) và [bảng ảnh chuẩn bị trước lượt rà](../data/processed/policenta_void_3class_v3/examples.jpg) phân biệt cả các ca chưa rõ. P254 dòng 1 nghi thiếu một lớp xếp chồng. P020 dòng 6 thấy hàng lùi sâu. Cả hai giữ ở trạng thái bỏ qua. Không tự thêm, chia, gộp hay dịch Void.

## Ảnh và khung

| Tập | Lưu | V2 có lớp | V3 dùng chính | G1 | G2 | G3 | Bỏ qua vùng | Sai đối tượng | Void gốc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Train | 682 | 646 | 612 | 1.755 | 145 | 1.083 | 1.631 | 23 | 4.637 |
| Validation | 197 | 186 | 179 | 427 | 43 | 347 | 472 | 5 | 1.294 |
| Test | 112 | 111 | 106 | 349 | 38 | 146 | 218 | 3 | 754 |
| Liên quan test | 54 | 54 | 0 | 176 | 10 | 94 | 84 | 8 | 372 |
| **Tổng** | **1.045** | **997** | **897** | **2.707** | **236** | **1.670** | **2.405** | **39** | **7.057** |

Tổng 4.613 Void có lớp bao gồm 280 khung của 54 ảnh liên quan test chỉ để đối chiếu. Ba tập chính có 2.983 khung train, 817 khung validation và 533 khung test. Cả 2.405 dòng chưa đủ căn cứ và 39 dòng sai đối tượng đều được giữ lại trong sổ nguồn.

Trong 70 ảnh train bị bỏ qua toàn ảnh, 61 có vùng chưa rõ, 6 không có dòng nguồn, 3 chỉ chứa vùng sai đối tượng. Validation có 16 ảnh chưa rõ và 2 ảnh nguồn rỗng. Test có 6 ảnh chưa rõ. Không có ảnh âm được người rà xác nhận cho cả ba lớp. Dự đoán trên ảnh bỏ qua toàn phần không đóng góp vào điểm. Vẫn có 109/42/12 ảnh train/validation/test chỉ có G2 hoặc G3 và được sử dụng. Không đánh đồng ảnh thiếu G1 với ảnh không có đối tượng.

G1 hẹp chiếm 864/1.755 trên train và 216/427 trên validation. Toàn bộ G2 có cạnh ngắn dưới 32 px khi quy cạnh dài về 640. Trung vị G2 ở train và validation đều là 16,15 px. G1 nhiều gấp 12,10 lần G2 trong train. Vùng trống chưa được đánh dấu ở ngoài phạm vi Void có thể bị tính là báo nhầm. Tỷ lệ mất cân bằng, chi tiết ảnh nhỏ và cách hiểu nhãn đều có thể ảnh hưởng kết quả.

## Kiểm tra nhất quán

Đã rà theo [106 bảng ẩn nhãn](../data/working/label_review/policenta_v3/sheets.json) trước khi so với V2. [Mẫu rà lặp](../data/processed/policenta_void_3class_v3/sample.json) gồm 69 ảnh train và validation, ưu tiên ca hiếm, G1 hẹp, G4–G6 trước đây, ca đổi nhãn và ca ranh giới. Hàng là kết luận lượt đầu, cột là lượt rà lặp, trước khi phân xử.

| Lượt đầu | G1 | G2 | G3 | Bỏ qua | Sai đối tượng | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| G1 | 169 | 4 | 4 | 17 | 1 | 195 |
| G2 | 12 | 9 | 0 | 2 | 0 | 23 |
| G3 | 5 | 0 | 76 | 53 | 0 | 134 |
| Bỏ qua | 36 | 5 | 36 | 139 | 6 | 222 |
| Sai đối tượng | 0 | 0 | 0 | 6 | 3 | 9 |

Đồng ý 396/583 (67,92%). Có 161/187 bất đồng liên quan đến quyết định bỏ qua. Sau khi xem ảnh rộng hơn ở [bảng 1](../data/working/label_review/policenta_v3/repeat/dis0.jpg), [bảng 2](../data/working/label_review/policenta_v3/repeat/dis80.jpg) và [bảng 3](../data/working/label_review/policenta_v3/repeat/dis160.jpg), đã điều chỉnh 121 kết luận đầu. [Từng quyết định](../data/processed/policenta_void_3class_v3/decisions.csv) có thời điểm ghi lô, tác nhân, ký hiệu và căn cứ.

Đây là kiểm tra lặp bằng tác nhân AI. Mẫu có chủ đích và phân công tác nhân theo lô có thể làm lẫn khác biệt cảnh với khác biệt người chấm. Chưa có thẩm định độc lập của con người. Chỉ 9/23 trường hợp G2 lượt đầu giữ nguyên giữa hai lượt. Không dùng tỷ lệ đồng ý làm ước lượng độ chính xác nhãn toàn bộ dữ liệu. Nếu xây phiên bản kế tiếp, ưu tiên người rà độc lập đối với ranh giới G1/G2 và G3/vùng chưa rõ trên tập phát triển. Giữ nguyên đánh giá V3.

### Chuyển từ V2 sang V3 trên train

| V2 | G1 | G2 | G3 | Bỏ qua | Sai đối tượng |
|---|---:|---:|---:|---:|---:|
| G1 | 1.210 | 28 | 21 | 121 | 0 |
| G2 | 130 | 87 | 2 | 47 | 0 |
| G3 | 62 | 4 | 961 | 656 | 5 |
| G4 | 50 | 3 | 72 | 232 | 1 |
| G5 | 127 | 4 | 12 | 246 | 1 |
| Sai đối tượng | 40 | 5 | 4 | 160 | 15 |
| Chưa rõ | 136 | 14 | 11 | 169 | 1 |

[Đối chiếu đủ bốn tập và thống kê kích thước](../data/processed/policenta_void_3class_v3/audit.json) gồm lý do bỏ qua. Ở train có 654 vùng do độ sâu, che khuất hoặc chói, 861 vùng nghi thiếu lớp và 116 vùng thiếu chi tiết.

## Kiểm tra hình học và nhóm cảnh

Đối soát được 1.045 hash ảnh khác nhau, không có bbox trùng tuyệt đối. P491 dòng 3–4 có IoU 0,788 cùng vùng hàng lùi, cả hai được giữ và bỏ qua. P518 dòng 17 G1 và dòng 18 sai đối tượng chồng nhẹ, IoU 0,045. G1 hợp lệ vẫn được giữ.

[Đối chiếu ảnh gần trùng](../data/processed/policenta_void_3class_v3/review.json) bằng pHash toàn ảnh, vùng giữa và hồ sơ trước đây cho 20 cặp nghi vấn. P108/P174 cùng nhóm validation, P427/P546 cùng nhóm train. Khi rà ảnh còn thấy P762/P772 và P588/P799 cùng kệ trong train. Giữ nguyên group_id V2, giới hạn lặp bằng sampling_group chung theo từng cặp. Trong 612 ảnh train đủ điều kiện còn 560 nhóm lấy mẫu. Không phát hiện nhóm test lịch sử trong train hoặc validation. Kiểm tra này có thể bỏ sót ảnh đổi góc mạnh. Không đưa 54 ảnh liên quan test vào học, chọn mô hình, đo tốc độ hay điểm chính.
