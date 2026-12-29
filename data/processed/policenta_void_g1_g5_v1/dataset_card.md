# Policenta v15 · Phân loại Void G1–G5

Mỗi nhãn dùng đúng một dòng Void gốc. Khung chữ nhật giữ tọa độ nguồn. Khi xuất nhãn bbox, đa giác được biểu diễn bằng khung bao của chính đa giác đó và sổ nhãn giữ dòng nguồn.

| Tập | Ảnh | Void gốc | G1 | G2 | G3 | G4 | G5 | Chuyển từ G6 | Khung sai | Còn mơ hồ | Chưa rà lại |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 682 | 4637 | 1380 | 266 | 1688 | 362 | 390 | 378 | 224 | 327 | 0 |
| val | 197 | 1294 | 398 | 70 | 452 | 117 | 122 | 128 | 55 | 80 | 0 |
| test | 112 | 754 | 292 | 74 | 280 | 41 | 15 | 53 | 7 | 45 | 0 |
| test_related | 54 | 372 | 130 | 28 | 132 | 22 | 31 | 38 | 17 | 12 | 0 |

Tập `test_related` chỉ dùng đối chiếu cùng cảnh. Ba tập chính giữ nguyên split và group_id.

Nhãn chỉ bao phủ các Void nguồn. Vùng mơ hồ hoặc chưa rà lại có tọa độ trong `ignore_regions.json`. Ảnh có tệp nhãn rỗng chỉ có nghĩa là chưa có khung trong năm lớp theo phạm vi Void nguồn. Trình train và bộ chấm cần hỗ trợ dữ liệu có nhãn một phần để dùng gói này.

[Xem nhãn trên ảnh](tra_cuu.html) · [Cấu hình dữ liệu](data_spec.yaml) · [Danh mục ảnh](manifest.csv) · [Sổ Void](nhan_theo_void.csv) · [Tọa độ bỏ qua](ignore_regions.json) · [Tệp khóa](lock.json)

Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. [Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)
