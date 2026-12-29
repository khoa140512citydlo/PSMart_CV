# Tập test công khai mở rộng

Bản `public_test/v001` chốt đủ 112 ảnh Policenta v15 và 50 ảnh FYP v4 theo quyết định người dùng ngày 11/12/2026. Ảnh giữ nguyên byte nguồn. Nhãn dùng 20 bản từ test đã khóa, 2 bản sửa đã duyệt và 140 nhãn nguồn được chốt theo lô. Cột `label_origin` trong manifest ghi nguồn nhãn từng ảnh. Nhãn đóng gói dùng lớp 0 `empty_space`.

Có 162 tệp ảnh, 152 ảnh khác nhau theo SHA-256, 1094 khung và 2 ảnh âm tính đã xác nhận. Các bản trùng byte vẫn có trong tập đã chốt. Cột `duplicate_of` chỉ ảnh đại diện. Số nhóm từ audit là số nhóm theo liên kết đã biết và ứng viên, chưa phải số cảnh độc lập đã xác minh.

Đã đối chiếu SHA-256, pHash với ngưỡng Hamming 6 và liên kết toàn ảnh, mảnh ảnh từ audit đã có với 749 train và 214 validation của `public_v1`. Các nhãn chốt theo lô kế thừa độ đầy đủ của nhãn nguồn. Khi chấm, báo điểm trên đủ 162 ảnh và điểm theo ảnh đại diện SHA-256 để thấy ảnh hưởng của bản trùng.

Hai nguồn khai báo CC BY 4.0 trong bản xuất. [Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · [FYP v4](https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4)

[Manifest](manifest.csv) · [Liên kết ảnh](group_links.csv) · [Tệp khóa](lock.json)
