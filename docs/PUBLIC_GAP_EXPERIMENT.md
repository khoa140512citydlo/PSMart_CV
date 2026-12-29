# Rà nhãn và đối chứng detector trên dữ liệu công khai

Quy trình này dùng Policenta, FYP và Retail trong `public_v5`. Gói đã tạo gồm **120 ảnh validation, 160 ảnh train và 54 ảnh dự phòng**. Hai phần validation có 60 ảnh chính mỗi phần, với nhóm cảnh riêng. Gói chỉ chứa ảnh công khai. [Trình rà ảnh](../data/working/label_review/public_v5_gap_review_v1/review.html) · [Danh sách và thứ tự mẫu](../data/working/label_review/public_v5_gap_review_v1/sample.csv) · [Bằng chứng tách nhóm](../data/working/label_review/public_v5_gap_review_v1/group_audit.json).

## Rà nhãn

Mở `review.html` của gói bằng trình duyệt trên máy. Có thể mở bằng PowerShell từ workspace.

```powershell
Start-Process -FilePath (Resolve-Path '.\data\working\label_review\public_v5_gap_review_v1\review.html').Path
```

Rà ảnh gốc trước khi hiện khung cũ. Dùng chuột kéo khung mới, hoặc nhập tọa độ chuẩn hóa trái, trên, phải, dưới. Chỉ chọn **Có vùng trống** khi đã khoanh đủ vùng mục tiêu trong phạm vi. Chọn **Không có vùng trống** sau khi đã rà toàn ảnh. Nếu phạm vi hoặc biên chưa rõ, chọn **Giữ lại để rà thêm** và ghi lý do. Dùng ảnh dự phòng khi thiếu ảnh đủ điều kiện trong cùng nhóm mẫu. Tiến độ được lưu khi chọn **Xuất quyết định**. Lưu tệp JSON trong thư mục gói rà với tên `decisions.json`. Dùng **Mở kết quả đã lưu** để tiếp tục một lượt đang dở. [Quy tắc khoanh vùng](../data/working/label_review/relabel_001/labeling_rules.md).

Trang mặc định mở nhóm **Validation chính (120 ảnh)**, gồm hai phần *Chọn cấu hình* và *Đối chiếu*. Chọn **Train chính (160 ảnh)** khi đến lượt rà nhãn train. Nhóm **Ảnh dự phòng (54 ảnh)** dùng khi phải giữ lại ảnh chưa đủ rõ. Bạn có thể đổi nhóm trong cùng tab và xuất chung các quyết định vào một tệp. Trước khi tải lại hoặc đóng tab, bấm **Ghi quyết định** cho những ảnh đã rà xong rồi **Xuất quyết định**. Khung còn nháp chỉ nằm trong tab hiện tại.

Lệnh chấm chỉ cần đủ quyết định validation. Lệnh khóa A/B cần đủ cả hai lô. Chương trình giữ thứ tự của mẫu chính và dùng mẫu dự phòng sau quyết định giữ lại. Các nhãn trống trước đây được chốt theo lô nhưng chưa có quyết định âm tính rõ ràng được loại khỏi cả hai nhánh, trừ khi đã được xác nhận lại là âm tính.

Một số ca khởi đầu đã xem trực quan, chưa tính là quyết định người rà.

| Ảnh | Điểm cần xem |
|---|---|
| G016, G018 | Dãy hàng nhìn khá đầy. Kiểm tra các khe tối trên hàng thấp và phần bị hàng treo che trước khi chốt âm. |
| G017 | Chai và thùng được xếp thành chồng ngay trên pallet. Xác nhận phạm vi trưng bày trước khi quy nền tường bên trên là chỗ trống. |
| G053 | Vị trí giữa chai cam và chai xanh ở hàng trên có nền tối. Đối chiếu xem phần phải có chai đặt lùi hoặc khuất. |
| G055 | Khoảng rộng ở bên trái tầng áp chót là một ca có biên khá rõ. Rà thêm các tầng còn lại trước khi chốt toàn ảnh. |
| G112 | Ảnh có khung sát rìa ảnh và dải hở trên hàng thấp. Kiểm tra riêng các khung này theo mặt đỡ và nhịp bày. |

## Chấm lại và khóa dữ liệu

```powershell
$reviewFile = 'data/working/label_review/public_v5_gap_review_v1/decisions.json'
& '.\scripts\project-python.ps1' -B -m src.psmart.gap_experiment rescore --decisions $reviewFile
& '.\scripts\project-python.ps1' -B -m src.psmart.gap_experiment freeze --decisions $reviewFile
& '.\scripts\project-python.ps1' -B -m src.psmart.gap_experiment preflight
```

`rescore` dùng đúng dự đoán YOLO11n 640 px đã lưu và cùng ngưỡng 0,2311735 cho nhãn cũ và nhãn mới. Chạy lệnh này không có `--decisions` sẽ chỉ báo mốc nhãn cũ. Mốc đã đo trên 60 ảnh validation đối chiếu là **107 khung đúng, 74 báo nhầm, 119 bỏ sót, mAP50–95 22,11% và Recall khe hẹp 30,22%**. Đây là số đo trên nhãn trước khi rà lại. [Bảng mốc](../outputs/audits/gap_source_labels_20261211T190353Z_26517kgt/report.md).

`freeze` tạo `data/processed/public_v5_gap_ab_v1` với hai nhánh A và B. Hai nhánh giữ đúng ảnh, nhóm và thứ tự. Cả hai dùng cùng nhãn validation đã rà. Nhánh B chỉ thay nhãn train của lô được duyệt. Bộ kiểm tra so hình, nhãn, hash, trạng thái và nhóm theo từng tập trước khi cho chạy. Thư mục `.venv`, cache và dữ liệu sinh ra vẫn nằm trong workspace trên D.

## Lệnh chạy đối chứng sau khi kiểm tra đạt

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.gap_experiment train --arm a --seed 42 --smoke
& '.\scripts\project-python.ps1' -B -m src.psmart.gap_experiment train --arm a --seed 42
& '.\scripts\project-python.ps1' -B -m src.psmart.gap_experiment train --arm b --seed 42
& '.\scripts\project-python.ps1' -B -m src.psmart.gap_experiment compare --seed42 '<RUN_A>' '<RUN_B>'
```

Dùng thư mục được in ở dòng `Run directory`. Lần lượt chạy từng lệnh train. Nếu seed 42 qua điều kiện, lặp lại A và B với `--seed 43`, rồi truyền thêm `--seed43 '<RUN_A_43>' '<RUN_B_43>'` cho `compare`. Mỗi run có cấu hình, hash, checkpoint, ngưỡng, dự đoán theo từng phần validation và bảng kết quả riêng. Ngưỡng chọn ở `val_tune` trong mức báo nhầm của mốc trước khi sinh dự đoán trên `val_audit`.

Lượt 960 px dùng `--image-size 960 --base-run '<RUN_640>' --smoke` sau khi run 640 cùng nhánh và seed cho thấy chênh Recall vùng rộng so với vùng hẹp ít nhất 10 điểm. Sau khi smoke đạt, chạy lại cùng tham số với `--smoke-run '<RUN_SMOKE_960>'` thay cho `--smoke`. Nguồn công khai độc lập cho lượt thêm ảnh và test mới chưa xác định trong workspace. Kết quả test cũ được giữ làm bằng chứng lịch sử.
