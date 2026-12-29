# Policenta v15 đã rà và khóa

Phiên bản policenta_reviewed_v1 mở rộng từ bản thử public_v0. Nguồn công khai là Policenta v15, giấy phép CC BY 4.0 theo hồ sơ bản xuất. Các quyết định rà nhãn của dự án được lưu trong manifest. [Nguồn Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

| Tập | Ảnh | Dương | Âm | Khung |
|---|---:|---:|---:|---:|
| train | 144 | 95 | 49 | 265 |
| val | 52 | 36 | 16 | 117 |
| test | 20 | 18 | 2 | 50 |

Ảnh 416 × 416 giữ byte từ bản xuất, với tiền xử lý Stretch của nguồn. Nhãn được lưu theo định dạng YOLO chuẩn hóa. Chỉ nhóm 1 đã duyệt dùng lớp 0 empty_space. Ảnh âm đã xác nhận dùng tệp TXT rỗng.

## Cách chọn ảnh và bảo vệ test

- Train và validation giữ split nguồn. Đã lấy ảnh có nhãn toàn ảnh hoàn chỉnh từ bản làm việc train_val_annotations_002, rồi kiểm tra nhóm gần trùng. Bản chọn giữ một đại diện của nhóm trùng hoặc nghi cùng cảnh trong phần phát triển, ưu tiên giữ đại diện validation nếu một nhóm có cả hai split.
- Đã gác 16 ảnh train/validation đã duyệt do có khả năng liên quan tới test hoặc trùng nhóm với ảnh đại diện. Ảnh còn nhãn nháp, chưa xác định vùng hoặc cách ly nằm ngoài gói huấn luyện. [Bản chọn và lý do](selection.json)
- 20 ảnh test, nhãn và danh sách thành viên được sao nguyên byte từ public_v0. Quyết định giữ ảnh phát triển dựa trên kiểm kê nguồn, nhóm đã ghi và so khớp tự động. Chỉ dùng phần test để chấm sau khi đã chọn mô hình và ngưỡng bằng validation.
- Bản này là tập con do dự án chọn. Đối chiếu ảnh cùng cảnh có giới hạn khi góc nhìn và phần kệ thay đổi. Metadata nguồn chưa xác nhận đầy đủ buổi chụp. Test có hai ảnh âm tính, nên kết quả báo nhầm trên ảnh không có vùng trống có phạm vi hẹp.

## Kiểm tra và tái tạo

```powershell
& '.\scripts\project-python.ps1' -m src.psmart.build_policenta_reviewed --verify
```

Dùng cùng dữ liệu đầu vào và bản chọn đã lưu, chạy lệnh trên bỏ tùy chọn verify để tái tạo ở workspace có đích trống. Công cụ xác minh tệp trước khi công bố và từ chối ghi đè. [Manifest](manifest.csv) · [Tệp khóa](lock.json) · [Khung train](overlays/train.jpg) · [Khung validation](overlays/val.jpg)
