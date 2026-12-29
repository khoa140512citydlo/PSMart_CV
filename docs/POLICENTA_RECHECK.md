# Rà lại nhãn Policenta v15

**Bản hiện hành `policenta_void_g1_g5_v2` dùng năm nhãn G1–G5.** Đã xem lại các khung G6 cũ trên ảnh phóng từ đúng khung và ngữ cảnh nguồn. Vùng thiếu căn cứ lưu riêng bằng tọa độ bỏ qua. Khung xác định sai lưu lý do loại. Bản giữ đủ 7.057 dòng Void gốc trên 1.045 ảnh. [Tra nhãn trên ảnh](../data/processed/policenta_void_g1_g5_v2/tra_cuu.html) · [Hồ sơ bản năm lớp](../data/processed/policenta_void_g1_g5_v2/dataset_card.md)

**Đã chốt toàn bộ split chính theo xác nhận của người dùng trong `policenta_void_approved_v1`.** Bộ YOLO gồm 682 ảnh train, 197 validation và 112 test. Chỉ xuất G1 từ khung Void nguồn. 384 ảnh có 0 G1 theo phạm vi nhãn nguồn, trong đó 68 ảnh từng được xác nhận âm toàn ảnh. Nhóm 54 ảnh liên quan tới test giữ trong tập đối chiếu bổ sung. [Bộ đã chốt](../data/processed/policenta_void_approved_v1/dataset_card.md) · [Bằng chứng chốt theo lô](../data/processed/policenta_void_approved_v1/signoff.json)

**Bộ đầy đủ `policenta_void_full_v1` giữ cả 1.045 ảnh Policenta.** 682 ảnh train, 197 validation và 112 test giữ split hiện hành. 54 ảnh liên quan tới test dùng đối chiếu bổ sung cùng cảnh. Cả 7.057 vùng `Void` nguồn giữ nguyên hình học và nhóm đã rà. Ảnh có nhãn theo vùng lưu trạng thái nền chưa xác nhận. [Hồ sơ bộ đầy đủ](../data/processed/policenta_void_full_v1/dataset_card.md) · [Manifest đầy đủ](../data/processed/policenta_void_full_v1/manifest.csv)

**Đã chốt phiên bản `policenta_void_chot_v1`.** Bản khóa có 145 ảnh train, 50 validation và 41 test. Trong đó 169 ảnh có G1 và 67 ảnh âm đã được người dùng xác nhận trước đây. Tất cả 463 khung xuất YOLO có tọa độ khớp dòng `Void` gốc. Hồ sơ ghi quyết định cho đủ 1.045 ảnh và từng khung nguồn. [Hồ sơ bản khóa](../data/processed/policenta_void_chot_v1/dataset_card.md) · [Quyết định theo ảnh](../data/processed/policenta_void_chot_v1/quyet_dinh_anh.csv) · [Cấu hình YOLO](../data/processed/policenta_void_chot_v1/data.yaml)

Đã rà lại ở cấp toàn ảnh các trường hợp G1 từng là đề xuất trước khi khóa. Ảnh còn khả năng có ô trống mặt trước chưa được chốt, nhãn cũ chưa truy được về Void hoặc hồ sơ âm chưa đủ được giữ riêng. Tất cả ảnh đã giữ theo nhóm test tiếp tục nằm ngoài bộ train, validation và test mới.

**Bản sáu nhóm trước đây** giữ hình học, mã ảnh và thứ tự dòng nguồn cho 7.057 khung. Danh mục có 8 ảnh nhãn nguồn rỗng và 54 ảnh giữ riêng. Lượt đó rà trực quan thêm 745 khung chưa có nhóm theo hồ sơ. [Tra từng ảnh và từng Void](../data/working/label_review/policenta_v15_recheck_v1/phan_nhom_void_toan_bo_v2/tra_cuu.html) · [Bảng phân nhóm cũ](../data/working/label_review/policenta_v15_recheck_v1/phan_nhom_void_toan_bo_v2/bao_cao.md)

Lượt đối chiếu trước ghi 74 khung G1 hiện tại chưa ghép được với `Void` nguồn. Bảng mới dùng danh mục `Void` nguồn làm danh sách vùng duy nhất. [Đối chiếu G1 hiện tại với Void](../data/working/label_review/policenta_v15_recheck_v1/doi_chieu_void_toan_bo_v1/bao_cao.md)

Bản rà chín ảnh trước đó hiển thị khung `Void` nguồn và nhóm rà mới, gồm cả ví dụ về vùng từng được đánh dấu bổ sung. [Bảng ảnh validation](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/gan_nhan_009_v3_doi_chieu/doi_chieu_val.jpg) · [Bảng ảnh train](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/gan_nhan_009_v3_doi_chieu/doi_chieu_train.jpg)

Lượt hiện tại dùng riêng Policenta v15. Mã ảnh `P001` đến `P991` tra trong [trang rà ảnh](../data/working/label_review/policenta_v15_recheck_v1/review.html). Trang mở ở validation và có nhóm train, test riêng. Chọn **Hiện khung cũ** để đối chiếu. Tệp xuất từ **Xuất quyết định** dùng để mở lại lượt rà trong cùng gói. Các tệp dữ liệu đã khóa và kết quả huấn luyện trước đây vẫn được bảo toàn.

## Quy tắc nhãn

Trong bản năm lớp, G1–G5 dùng mã YOLO 0–4 và áp dụng theo từng Void nguồn. Chốt ảnh âm toàn ảnh sau khi rà đủ các kệ nhìn thấy và có xác nhận của người rà. Các vùng chưa đủ căn cứ lưu bằng tọa độ bỏ qua.

| Nhóm | Dấu hiệu dùng khi rà |
|---|---|
| 1. Trống thật | Vị trí bày hàng bỏ trống có thể nhận ra qua mặt đỡ, ray, vách hoặc nhịp xếp hàng. Khoanh sát phần trống nhìn thấy. |
| 2. Hở giữa | Khe tự nhiên giữa sản phẩm theo nhịp bày của dãy. |
| 3. Hở trên | Khoảng chiều cao thường chừa phía trên sản phẩm còn bày. |
| 4. Nghi vơi | Dấu hiệu vơi ở mặt trước hoặc lớp trên, cần xác định vị trí bày. |
| 5. Nghi vơi sâu | Phần sâu có dấu hiệu thiếu hàng trong khi mặt trước còn hàng. |

Đọc [quy tắc và ví dụ đã thống nhất](../data/working/label_review/relabel_001/labeling_rules.md).

## Kiểm tra kỹ thuật

Đã đối chiếu SHA-256 với ZIP và danh mục kiểm kê của toàn bộ **1.045 ảnh nguồn**, mở ảnh để kiểm tra kích thước và hướng, rồi kiểm tra nhãn gốc `0: Void`. Tìm thấy 8 tệp nhãn nguồn rỗng và 5 dòng có 13 cột ở 2 ảnh. Hai ảnh này đã có nhãn bbox chuẩn hóa trong phần đang dùng. Kiểm tra 991 cặp hiện hành gồm hash, ảnh và nhãn đúng split, lớp, tọa độ, khung lặp cùng ảnh, SHA-256 ảnh và nhóm cảnh đã ghi giữa các split.

| Tập | Ảnh | Có khung | Tệp nhãn rỗng | Khung `empty_space` | Nhãn rỗng cần xác nhận riêng sau khi tra hồ sơ |
|---|---:|---:|---:|---:|---:|
| Train | 682 | 629 | 53 | 2.450 | 5 |
| Validation | 197 | 175 | 22 | 670 | 4 |
| Test | 112 | 110 | 2 | 738 | 0 |
| **Tổng** | **991** | **914** | **77** | **3.858** | **9** |

Manifest hiện hành thiếu tổ hợp `decision=confirm_negative` và `reviewer=user` ở 11 ảnh nhãn rỗng. Tra lại `public_v0` cho thấy P880 và P881 đã được người dùng xác nhận từng ảnh. Hai ảnh và nhãn rỗng được kế thừa nguyên vẹn. Còn 9 ảnh cần xác nhận riêng, gồm P001–P004 ở validation và P198–P202 ở train. [Hồ sơ xác nhận gốc](../data/processed/public_v0/manifest.csv) · [4 ảnh validation](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/can_xac_nhan_val.jpg) · [5 ảnh train](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/can_xac_nhan_train.jpg)

Trong bản hiện hành, 368 ảnh có nguồn nhãn `source_void` hoặc `source_bulk_approved`, cần ưu tiên kiểm tra theo cùng quy tắc. Tập giữ riêng gồm 43 ảnh `test_related`, 3 ảnh `protected_test_group` và 8 ảnh `test_scene_candidate`. Kiểm tra kỹ thuật xác minh cấu trúc nhãn và ảnh, còn tính đúng và đủ của từng vùng cần xem trực quan.

[Nhãn theo ảnh](../data/working/label_review/policenta_v15_recheck_v1/nhan_theo_anh.csv) · [3.858 khung theo tọa độ chuẩn hóa](../data/working/label_review/policenta_v15_recheck_v1/nhan_theo_khung.csv) · [54 ảnh giữ riêng](../data/working/label_review/policenta_v15_recheck_v1/anh_giu_rieng.csv) · [Số liệu audit](../data/working/label_review/policenta_v15_recheck_v1/audit.json)

## Rà trực quan đợt đầu

Đã xem ảnh trước rồi hiện nhãn cũ cho **20 ảnh**. Mẫu gồm 11 ảnh nhãn rỗng được chọn theo manifest hiện hành và 9 ảnh có khung nguồn, chia cho ba split. Mẫu này phục vụ phát hiện dạng lỗi cần sửa. Có 46 khung cũ được đánh giá tại cấp vùng và một vùng mới được ghi chờ kiểm tra. Sáu đề xuất vùng nhóm 1 có tọa độ trong ba tệp YOLO nháp. Chín ảnh nhãn rỗng liệt kê ở trên và những đề xuất còn vùng chưa rõ đang chờ xác nhận. Còn 971 ảnh hiện hành chưa được xem trực quan ở lượt rà này.

| Ảnh | Kết quả đối chiếu |
|---|---|
| P018 · validation | C5–C8 là dải hở trên các bịch vẫn còn bày ở hai tầng đầu. Đề xuất nhóm 3. C1, C2, C4 có biên hoặc phạm vi chưa đủ rõ để chốt toàn ảnh. |
| P243 · train | C1 và C4 là các dải hở sát viền tầng. C2 cần xem có sản phẩm đứng lùi trong vùng tối hay không. |
| P955 · test | C3 là ô có vách chia và mặt đỡ lộ rõ. Giữ C3 và C1 trong bản nháp nhóm 1. N1 nằm trong khay thấp và chờ xác nhận. |
| P958 · test | C6 và C7 có mặt đỡ lộ ở tầng dưới. Các khung phía trên cần phân biệt với khoảng hở tự nhiên hoặc vơi lớp. |

[Ảnh ví dụ có đề xuất nhóm](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/vi_du_de_xuat.jpg) · [Ghi chú 20 ảnh](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/ghi_chu_theo_anh.csv) · [Đề xuất theo vùng](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/de_xuat_theo_vung.csv) · [Tọa độ YOLO nháp](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/nhap_yolo_nhom_1/)

Các đề xuất hiện là bản làm việc. Chưa đóng gói nhãn mới để huấn luyện. Trong lượt rà test, chỉ đối chiếu ảnh và nhãn, không dùng dự đoán mô hình để chọn vùng.

## Bản phân nhóm trước khi chuyển sang khung Void nguồn

Đã phóng to và phân loại lại 33 khung nguồn, đồng thời đánh dấu hai vùng cần làm rõ trên P201 và P202. P004 và P198 là ứng viên ảnh âm. Bảy ảnh còn lại có vùng chờ làm rõ. Lượt này chưa chốt được vùng nhóm 1 trên chín ảnh.

[Ảnh validation đã gắn nhóm](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/gan_nhan_009_v1/ra_nhan_val.jpg) · [Ảnh train đã gắn nhóm](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/gan_nhan_009_v1/ra_nhan_train.jpg) · [Bảng lý do và tọa độ theo vùng](../data/working/label_review/policenta_v15_recheck_v1/kiem_tra_truc_quan_001/gan_nhan_009_v1/nhan_theo_vung.csv)
