# Policenta v15 · Toàn bộ split đã chốt theo Void nguồn

Phiên bản dùng toàn bộ 991 ảnh thuộc train, validation và test theo split đã khóa của Policenta. Nhóm 54 ảnh liên quan tới cảnh test nằm trong tập đối chiếu bổ sung của `policenta_void_full_v1`.

| Tập | Ảnh | Ảnh có G1 | Ảnh 0 G1 theo nguồn | Khung G1 | Ảnh âm xác nhận toàn ảnh từ trước |
|---|---:|---:|---:|---:|---:|
| train | 682 | 404 | 278 | 1232 | 48 |
| val | 197 | 119 | 78 | 338 | 18 |
| test | 112 | 84 | 28 | 268 | 2 |

## Phạm vi nhãn

Người dùng chốt theo lô các nhóm đã gắn lên khung Void gốc. Chỉ G1 được xuất thành lớp YOLO `0: empty_space`. G2–G6 giữ nguyên trong sổ phân nhóm. Mỗi khung chữ nhật xuất giữ nguyên dòng tọa độ nguồn. 5 đa giác G1 dùng khung bao của chính đa giác nguồn cho detector bbox.

Tệp rỗng ghi rằng ảnh có 0 G1 trong những khung Void nguồn đã chốt. Số này gồm cả ảnh chưa có xác nhận âm toàn ảnh trong các lượt cũ. Vùng trống ngoài khung nguồn vẫn nằm ngoài phạm vi nhãn của thử nghiệm này. Khi huấn luyện một lớp, bộ chạy xem các vùng ngoài G1 là nền. Khi báo cáo cần diễn giải chỉ số theo phạm vi đó.

[Cấu hình YOLO](data.yaml) · [Manifest theo ảnh](manifest.csv) · [Phân nhóm từng Void](nhan_theo_void.csv) · [Phạm vi chốt theo lô](signoff.json)

Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. [Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)
