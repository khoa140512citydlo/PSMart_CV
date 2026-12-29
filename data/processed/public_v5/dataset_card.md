# Bộ dữ liệu public_v5

| Nguồn | Train | Validation | Test | Tổng |
|---|---:|---:|---:|---:|
| Policenta v15 | 682 | 197 | 112 | 991 |
| FYP v4 | 67 | 17 | 50 | 134 |
| Retail v2 | 595 | 184 | 19 | 798 |
| **Tổng** | **1344** | **398** | **181** | **1923** |

Thêm 51 ảnh âm tính Retail đã chốt theo lô, gồm 35 train, 10 validation và 6 test. Các ảnh giữ tập nguồn và dùng tệp nhãn YOLO rỗng để ghi nhận đã xác nhận không có vùng `empty_space`. Các tệp ảnh và nhãn của public_v4 được kế thừa nguyên vẹn.

Test có 175 cặp đã khóa từ public_v4 và 6 ảnh mới. Có 171 ảnh test phân biệt theo SHA-256. Hai khung nháp RT033 và RT191 nằm ngoài lô âm tính đã duyệt.

Các sổ `retail_decisions.csv` và `retail_boxes.csv` kế thừa lịch sử public_v4. Manifest ghi quyết định hiện tại cho từng ảnh. Ảnh và nhãn raw được lưu tại nguồn tương ứng.

[Cấu hình YOLO](data.yaml) · [Manifest](manifest.csv) · [51 ảnh bổ sung](negative_additions.csv) · [Xác nhận của người dùng](provenance/retail_v2.negative_001.json) · [Tệp khóa](lock.json)
