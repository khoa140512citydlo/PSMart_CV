# Bộ dữ liệu chung Policenta, FYP và Retail v2

| Nguồn | Train | Validation | Test |
|---|---:|---:|---:|
| Policenta v15 | 682 | 197 | 112 |
| FYP v4 | 67 | 17 | 50 |
| Retail v2 | 560 | 174 | 13 |
| **Tổng** | **1309** | **388** | **175** |

Ảnh và nhãn YOLO chia thành train, val và test theo thư mục tương ứng. Cả ba nguồn dùng lớp 0 empty_space.

Policenta và FYP dùng các tập đã khóa. Các ảnh Retail đủ nhãn giữ split nguồn. Tập test gồm 162 cặp ảnh–nhãn đã khóa và 13 ảnh Retail test nguồn. Test có 165 ảnh phân biệt theo SHA-256.

Retail có 747 ảnh và 4069 khung. Các vùng đã xem giữ kết quả rà. Các vùng chưa xem dùng nhãn empty của nguồn theo quyết định chốt theo lô. Chuyển đa giác đủ điều kiện thành khung bao chữ nhật. Sổ khung ghi nguồn của từng nhãn.

144 ảnh chỉ có nhãn sản phẩm và 7 ảnh còn lại thiếu nhãn vùng trống phù hợp. Các ảnh này lưu trong bản tổng public_v3 để truy vết.

[Cấu hình dữ liệu](data.yaml) · [Manifest](manifest.csv) · [Quyết định ảnh Retail](retail_decisions.csv) · [Nguồn từng khung Retail](retail_boxes.csv) · [Tệp khóa](lock.json)
