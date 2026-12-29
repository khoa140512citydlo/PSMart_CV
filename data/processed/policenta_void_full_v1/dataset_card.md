# Policenta v15 đầy đủ theo khung Void nguồn

Bộ đầy đủ giữ 1.045 ảnh và 7.057 khung Void gốc đã phân nhóm. Nhãn một lớp nhận diện vùng trống lấy từ G1.
Các ảnh liên quan tới test dùng làm tập đối chiếu bổ sung cùng cảnh. Split của 991 ảnh chính được giữ nguyên.

| Tập | Ảnh | Nhãn toàn ảnh đã chốt | Có nhãn theo vùng | Chưa có vùng giám sát | Đối chiếu bổ sung |
|---|---:|---:|---:|---:|---:|
| train | 682 | 145 | 458 | 79 | 0 |
| val | 197 | 50 | 129 | 18 | 0 |
| test | 112 | 41 | 68 | 3 | 0 |
| test_related | 54 | 0 | 0 | 0 | 54 |

## Quy ước dữ liệu

Trong `annotations/`, mỗi ảnh có danh sách khung `Void` gốc và vai trò giám sát. Với `full`, ảnh có hồ sơ nhãn một lớp đã khóa. Với `regions_only`, dùng bằng chứng trong từng vùng và giữ nền ngoài vùng đó ở trạng thái chưa xác nhận. Với `none`, ảnh nằm trong split nhưng chưa có vùng giám sát đủ căn cứ. `reference_only` giữ vị trí đã xác định trong nhóm kiểm tra bổ sung.

Mỗi vùng có `positive` cho G1, `local_background` cho G2/G3 phù hợp, hoặc `ignore` khi chưa rõ. Nếu vùng chồng nhau, ưu tiên vùng dương và vùng bỏ qua trước khi dùng vùng làm nền. Các vùng giữ `raw_row`, `source_line` và đa giác nguồn nếu có. Bằng chứng đề xuất được ghi riêng.

Để huấn luyện G1 trên split đầy đủ theo dữ liệu này, trình huấn luyện và bộ chấm cần xử lý nhãn một phần. Cấu hình một lớp hiện có tiếp tục dùng bản khóa `policenta_void_chot_v1` khi cần nhãn toàn ảnh.

[Danh mục toàn bộ ảnh](manifest.csv) · [Phân nhóm Void](phan_nhom_void.csv) · [Tệp khóa](lock.json)

Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. [Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)
