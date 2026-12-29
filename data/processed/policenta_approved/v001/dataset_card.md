# Policenta v15 đã chốt nhãn

Phiên bản `policenta_approved/v001` thu thập đủ 266 ảnh phát triển đã chốt nhãn theo danh mục và kế thừa 20 ảnh kiểm thử. Ảnh giữ riêng có đủ cặp ảnh và nhãn trong `held/`.

| Tập | Ảnh | Dương | Âm | Khung | Nhóm |
|---|---:|---:|---:|---:|---:|
| train | 188 | 140 | 48 | 392 | 185 |
| val | 65 | 47 | 18 | 140 | 61 |
| test | 20 | 18 | 2 | 50 | 20 |

Giữ riêng 13 ảnh. `test_related` ghi liên kết đã biết hoặc nghi cùng cảnh với test. `exact_duplicate` ghi bản sao trùng byte của một đại diện.

Mỗi nhóm phát triển dùng chung một split. Nhóm có ảnh nguồn validation ưu tiên vào validation. Các ảnh còn lại giữ split nguồn nếu nhóm cho phép. Đây là cách chia theo nhóm của dự án. Cột `source_split` truy lại split của bản xuất. Số nhóm dựa trên bằng chứng đã rà và ứng viên gần trùng đang theo dõi.

Nhãn định dạng YOLO, lớp 0 `empty_space`. Ảnh âm tính đã xác nhận dùng tệp TXT rỗng. Bộ 20 ảnh test và nhãn giữ nguyên byte từ `public_v0`.

Ảnh gốc do Policenta công bố theo CC BY 4.0. Dự án đã rà và sửa nhãn. [Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · [Giấy phép CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Sử dụng và bổ sung

Dùng `data.yaml` hoặc `manifest.csv` của cùng một phiên bản khóa cho cả ba mô hình. Khi có thêm ảnh Policenta được duyệt, xuất lại từ danh mục nhãn làm việc đầy đủ vào phiên bản kế tiếp trong thư mục `policenta_approved`.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.build_policenta_approved --version v001 --verify
```

[YAML cho huấn luyện](data.yaml) · [Manifest train, validation, test](manifest.csv) · [Danh mục toàn bộ ảnh đã chốt nhãn](collection.csv) · [Liên kết theo nhóm](group_links.csv) · [Tệp khóa](lock.json)
