# Policenta v15 · V3

Bản chia tùy chỉnh · 1.045 ảnh 416 × 416 · 7.057 dòng Void gốc · 5 đa giác xuất khung bao.
[Tra ảnh](tra_cuu.html) · [Quy tắc](rules.md) · [Ví dụ](examples.jpg) · [Sổ từng dòng](nhan_theo_void.csv) · [Khóa](lock.json)

| Tập | Ảnh | Thực dùng | Nhóm V2 | Void | G1 | G2 | G3 | G1 hẹp | Bỏ qua vùng | Sai đối tượng | Bỏ qua ảnh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 682 | 612 | 618 | 4637 | 1755 | 145 | 1083 | 864 | 1631 | 23 | 70 |
| val | 197 | 179 | 178 | 1294 | 427 | 43 | 347 | 216 | 472 | 5 | 18 |
| test | 112 | 106 | 108 | 754 | 349 | 38 | 146 | 201 | 218 | 3 | 6 |
| test_related | 54 | 0 | chưa gán | 372 | 176 | 10 | 94 | 107 | 84 | 8 | 4 |

Kiểm tra lặp bởi tác nhân AI trên 69 ảnh phân tầng. Đồng ý 396/583 (67.9%) theo lớp hoặc trạng thái. Đã phân xử 187 bất đồng và đổi 121 kết luận so với lượt đầu. Mẫu ưu tiên ca khó, chưa có xác nhận người thật.
Không có ảnh âm đã xác nhận cả ba lớp. Bỏ qua toàn ảnh khi chưa có đối tượng đủ căn cứ. Ngoài Void không bảo đảm gắn nhãn hết. Test đã từng chấm trong V2. 54 ảnh liên quan test chỉ tra cứu. Không dùng kết quả để suy ra mức tồn kho.
Giữ mã nhóm V2. Khi lấy mẫu, P762/P772 và P588/P799 tính chung theo từng cặp. P491 dòng 3–4 chồng lấn, giữ cả hai ở vùng bỏ qua.
[Kích thước, lý do, chuyển lớp và rà lặp](audit.json) · [Kiểm kê](inventory.json) · [Cặp gần trùng](review.json) · [Ca phân xử](adjudication.json).
Cạnh ngắn dưới 32 px sau khi quy cạnh dài về 640 là hẹp. Đọc mã lý do trong rules.md.
[Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · CC BY 4.0 theo bản xuất. Đã phân nhóm Void và xử lý nhãn một phần.