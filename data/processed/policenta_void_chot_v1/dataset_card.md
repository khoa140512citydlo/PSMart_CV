# Policenta v15 đã chốt nhãn theo Void nguồn

Tập con chỉ dùng Policenta v15. Tập train, validation và test kế thừa nhóm cảnh và split của public_v5. Bảng quyết định bao phủ đủ 1.045 ảnh và 7.057 dòng Void nguồn.

| Tập | Ảnh | Có G1 | Âm đã xác nhận | Khung G1 |
|---|---:|---:|---:|---:|
| train | 145 | 98 | 47 | 270 |
| val | 50 | 32 | 18 | 81 |
| test | 41 | 39 | 2 | 112 |

Đã rà lại 62 ảnh có G1 đề xuất để chốt ở cấp toàn ảnh. Có 21 ảnh được duyệt trong lượt đó.

Chỉ xuất G1 thành lớp `0: empty_space`. Khung chữ nhật giữ đúng dòng Void nguồn. Có 0 vùng đa giác được xuất bằng khung bao của chính đa giác nguồn. G5 nằm ngoài mục tiêu phát hiện ô trống nhìn rõ ở mặt bày. Ảnh còn G4, G6 chưa được loại, hoặc G1 cũ chưa ghép chắc với nguồn được giữ riêng. Ảnh âm có hồ sơ người dùng xác nhận cả ảnh.

## Quyết định theo ảnh

| Quyết định | Số ảnh |
|---|---:|
| `am_chua_xac_nhan` | 42 |
| `am_da_chot` | 67 |
| `anh_chua_chot` | 41 |
| `duong_da_chot` | 169 |
| `g1_cu_chua_doi_chieu` | 43 |
| `giu_nhom_test` | 54 |
| `vung_chua_ro` | 604 |
| `vung_tung_cach_ly` | 25 |

Đây là tập con đã qua lọc, nên điểm đo áp dụng cho tập con này. Tập test có ít ảnh âm, cần lưu ý khi diễn giải tỷ lệ báo nhầm trên kệ đầy.

Nguồn Policenta v15, giấy phép CC BY 4.0 theo bản xuất. [Trang phiên bản](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15)

[Manifest](manifest.csv) · [Quyết định từng ảnh](quyet_dinh_anh.csv) · [Nhãn theo Void](nhan_theo_void.csv) · [Cấu hình YOLO](data.yaml) · [Tệp khóa](lock.json)
