# Bộ dữ liệu công khai tổng public_v2

Gói có **2.302 tệp ảnh** từ Policenta v15, FYP v4 và Retail v2.

| Phần | Số ảnh | Nguồn |
|---|---:|---|
| Train | 749 | public_v1 |
| Validation | 214 | public_v1 |
| Test | 162 | public_test/v001 |
| Giữ theo nhóm có liên hệ với test | 279 | public_v1 |
| Rà nhãn Retail | 898 | Retail v2 đã lọc trùng |

Test gồm 152 ảnh phân biệt theo SHA-256. Tập 162 tệp đã gồm 20 ảnh test kế thừa từ public_v1.

Retail có 40 ảnh đã xem trực quan và 858 ảnh chờ rà. Có 30 khung Trống thật nháp trên 14 ảnh. Thư mục retail_review lưu ảnh theo mã RT, nhãn nguồn gồm khung và đa giác, các khung nháp và ảnh đánh số.

Cấu hình mô hình dùng lớp 0 empty_space và trỏ tới các phần train, validation và test đã khóa. Cột source_split ghi tập do nguồn cung cấp.

[Danh mục toàn bộ](collection.csv) · [Manifest train, validation và test](manifest.csv) · [Cấu hình dữ liệu](data.yaml) · [Nhãn và ảnh Retail](retail_review/README.md) · [Ảnh mẫu Retail](retail_review/mau_nhan_da_danh_so.jpg) · [Hồ sơ nguồn](provenance) · [Tệp khóa](lock.json)
