# Policenta public_v0

Bản đã khóa dùng cho lượt chạy thử kỹ thuật PS MART Shelf AI. 60 ảnh được chọn từ 65 ảnh đã duyệt của bản xuất Policenta v15. Bản xuất thực nhận 1.045 ảnh. Trang nguồn công bố 1.050 ảnh. Ảnh dùng trong bản này giữ split nguồn, vì vậy đây là tập con do dự án chọn và cần nêu phạm vi đó khi báo cáo.

Nguồn ảnh và nhãn gốc do Policenta công bố với giấy phép CC BY 4.0 theo bản xuất. PS MART Shelf AI rà, sửa các nhãn được xác nhận và lọc nhóm ảnh trước khi đóng gói. [Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Dữ liệu đã đóng gói

| Split | Ảnh | Có vùng trống | Không có vùng trống | Box |
|---|---:|---:|---:|---:|
| train | 23 | 17 | 6 | 35 |
| val | 17 | 15 | 2 | 41 |
| test | 20 | 18 | 2 | 50 |

Ảnh JPEG giữ nguyên byte từ bản xuất, kích thước 416 × 416 do tiền xử lý Stretch của nguồn. Khung theo YOLO `class cx cy width height`, chuẩn hóa theo ảnh này. Mã `0` trong các khung đã duyệt dùng tên `empty_space` ở bản dẫn xuất. Nhãn nguồn tên `Void`. Bản làm việc có thể đã giữ nguyên, bỏ hoặc thêm khung theo quyết định rà. Mỗi ảnh âm tính có một tệp TXT rỗng sau khi người rà xác nhận toàn ảnh. Các trạng thái, đường dẫn gốc, nhãn làm việc và mã SHA-256 nằm trong [manifest](manifest.csv).

## Ảnh liên quan và ảnh tạm gác

- `PV0-G01`. Hai góc validation chồng lấn rõ. Ảnh test có đoạn kệ liền kề với dãy chai xịt và chai nhãn cam tương tự. Giữ ảnh test làm đại diện để giảm nguy cơ chéo tập. [Ảnh đối chiếu](overlays/group_PV0-G01.jpg).
- `PV0-G02`. Các góc có dãy sản phẩm chăm sóc chân và mép kệ xanh chồng lấn. Giữ ảnh validation đã duyệt và tạm gác các góc liên quan. [Ảnh đối chiếu](overlays/group_PV0-G02.jpg).
- `PV0-G03`. Các ảnh có nhiều dãy chai xịt và gói tạo hương ở vị trí tương tự. Giữ một ảnh test để tránh tính nhiều góc chụp như các cảnh độc lập. [Ảnh đối chiếu](overlays/group_PV0-G03.jpg).
- `PV0-G04`. Dãy sản phẩm khử mùi nam, hộp đỏ trắng và thẻ giá có bố cục chồng lấn. Giữ một ảnh test làm đại diện. [Ảnh đối chiếu](overlays/group_PV0-G04.jpg).

DG001 có một ảnh Policenta được giữ ở test. Khi bổ sung FYP, giữ các thành viên liên quan ngoài train và validation. Năm ảnh từ danh sách đã duyệt được tạm gác trước khi khóa. Các ảnh còn chờ rà, ứng viên chưa giải quyết, FYP và PS MART nằm ngoài bản này. Mỗi nhóm đã xử lý đóng góp một ảnh vào bản thử. Số nhóm chụp độc lập của toàn bộ nguồn chưa được xác lập.

Tập test có hai ảnh âm tính. Kết quả báo nhầm trên tập con nhỏ này cần được diễn giải trong phạm vi tập. Các tập được giữ riêng khi chọn checkpoint và ngưỡng. Chưa áp dụng augmentation khi đóng gói.

## Tái lập và kiểm tra

Từ workspace PowerShell, chạy lệnh sau để kiểm tra bản đã khóa và mã SHA-256 của ảnh, nhãn, cấu hình và manifest.

```powershell
& '.\scripts\project-python.ps1' -m src.psmart.build_public_v0 --verify
```

Để tái tạo trong một workspace có đích `data/processed/public_v0` trống, dùng cùng bản xuất, nhật ký rà, nhãn làm việc và bản xem trước đã được ghi hash trong [lock.json](lock.json), rồi chạy lệnh dưới đây. Manifest lưu cả các dòng nhãn đã đóng gói để truy lại chính xác nội dung sau khi khóa. Công cụ kiểm tra rồi mới công bố và từ chối ghi đè bản đã có.

```powershell
& '.\scripts\project-python.ps1' -m src.psmart.build_public_v0
```

Các khung trong contact sheet được đọc từ TXT **sau khi đóng gói**. [Train](overlays/train.jpg) · [Validation](overlays/val.jpg) · [Test](overlays/test.jpg).
