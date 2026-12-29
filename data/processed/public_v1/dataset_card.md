# Bộ gộp Policenta v15 và FYP v4

Cùng dùng nhãn YOLO lớp 0 `empty_space`. Ảnh Policenta 416 × 416 và ảnh FYP 640 × 640 giữ kích thước của gói nguồn. Mỗi ảnh khớp một tệp nhãn cùng tên trong `labels/`.

| Tập | Policenta | FYP | Tổng ảnh | Khung |
|---|---:|---:|---:|---:|
| train | 682 | 67 | 749 | 2685 |
| val | 197 | 17 | 214 | 738 |
| test | 20 | 0 | 20 | 50 |

## Chia tập

Gộp ảnh liên quan theo các khớp ảnh toàn khung, ảnh bị lật và mảnh ghép. Các ảnh có liên hệ với tập test nguồn được giữ riêng. Chọn các nhóm trọn vẹn để đưa tỷ lệ validation của FYP gần nhất với bộ nguồn, đồng thời hạn chế đổi tập đang dùng của Policenta. Manifest ghi split gốc và bộ nhãn cha.

Đã xem xét 1243 ảnh phát triển từ hai bản được duyệt. Các ảnh giữ riêng nằm trong `held/` cùng nhãn. Bảng chia tập ghi lý do giữ riêng và ảnh đại diện cho các bản trùng. Bộ này dùng đúng 20 ảnh test và nhãn từ `public_v0`.

Nhãn kế thừa quyết định duyệt của hai bộ cha, gồm nhãn rà, nhãn làm việc được chốt và nhãn nguồn đã chấp thuận. Các ảnh ghép có thể còn phần cảnh giao nhau mà các phép đối chiếu chưa phát hiện. Kết quả test phản ánh 20 ảnh Policenta được giữ trước đó.

Nguồn ảnh và nhãn có giấy phép CC BY 4.0 theo hai bộ xuất. [Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · [FYP v4](https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4)

[Cấu hình YOLO](data.yaml) · [Manifest](manifest.csv) · [Bảng chia tập và giữ riêng](split_plan.csv) · [Liên kết ảnh](group_links.csv) · [Tệp khóa](lock.json)
