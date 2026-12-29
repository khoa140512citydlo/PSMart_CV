# Thử nghiệm phát triển V3 · Tác dụng của lấy mẫu và biến đổi ảnh

Cùng YOLO11n, seed 42, batch 4, 612 mẫu/epoch, 5 epoch và 765 bước cập nhật mỗi lượt. Chọn checkpoint theo mAP50–95 của validation và ngưỡng theo micro-F1 tại IoU 0,50. Báo số đo sau khi nạp lại checkpoint trên cùng 197 ảnh validation, trong đó 179 ảnh được chấm. Các lượt thăm dò độc lập với bốn lần huấn luyện chính.

[Ngân sách trước A](../outputs/experiments/policenta_v3_01/plan.json) · [Lựa chọn và số liệu đầy đủ](../outputs/experiments/policenta_v3_01/choice.json) · [Mã lấy mẫu](../src/psmart/v3_policy.py)

| Lượt 640 px | mAP50 | mAP50–95 | F1 | G1 đúng / 427 | G1 hẹp đúng / 216 | G2 đúng / 43 | G3 đúng / 347 | Báo nhầm G1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [A · Gốc](../outputs/train/v3_A_yolo11n_policenta_void_3class_v3_trial_20261212T220214Z_lwclcbmm/validation_results.json) | 35,19% | 14,440% | 52,17% | 295 | 129 | 3 | 86 | 200 |
| [B · Cân bằng](../outputs/train/v3_B_yolo11n_policenta_void_3class_v3_trial_20261212T220505Z_rdj7qfiz/validation_results.json) | 35,64% | 14,487% | 52,26% | 290 | 124 | 1 | 91 | 144 |
| [C · Biến đổi nhẹ](../outputs/train/v3_C_yolo11n_policenta_void_3class_v3_trial_20261212T220805Z_i3429os7/validation_results.json) | 34,31% | 14,377% | 52,34% | 312 | 144 | 0 | 96 | 233 |
| [D · Kết hợp](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_trial_20261212T221109Z_jsow0ye4/validation_results.json) | 35,09% | 14,543% | 52,33% | 292 | 126 | 0 | 117 | 174 |

## Cách đọc kết quả

- **B so với A** giảm 56 cảnh báo nhầm G1, đồng thời mất 5 G1 hẹp và 2 G2. Cân bằng số mẫu làm tăng số lần gặp G2, chưa cho thấy cải thiện Recall lớp này.
- **C so với A** phát hiện thêm 17 G1, trong đó có 15 G1 hẹp. Số báo nhầm G1 tăng 33. Nếu chỉ ưu tiên Recall G1 hẹp, C đạt cao nhất ở lượt ngắn.
- **D so với B và C** cao hơn lần lượt 0,056 và 0,166 điểm phần trăm mAP50–95. D thêm 2 G1 hẹp so với B nhưng thêm 30 báo nhầm G1. So với C, D giảm 59 báo nhầm G1 nhưng mất 18 G1 hẹp.
- **Chọn D** theo tiêu chí chính đã chốt. So với A, D nhỉnh hơn 0,103 điểm phần trăm mAP50–95 và giảm 26 báo nhầm G1. Đổi lại mất 3 G1 hẹp và 3 G2. F1 của C nhỉnh hơn D. Không có căn cứ nói D tốt nhất ở mọi mục tiêu hoặc chênh lệch ổn định qua các seed.

Cả bốn thử nghiệm đạt đỉnh mAP50–95 ở epoch 5, ngay cuối ngân sách thăm dò. Kết quả lựa chọn có thể đổi nếu dùng nhiều epoch hơn hoặc thăm dò trên detector khác.

### Kiểm tra G2

Ở ngưỡng đã chọn của D, trong 43 khung G2 chỉ 8 vị trí được ghép khi bỏ qua lớp và cả 8 bị phân loại sai. Khi ghép lại theo lớp xét cả điểm dưới ngưỡng, có 27 G2 với dự đoán đúng nằm dưới ngưỡng. Hai phép ghép độc lập nên không cộng hai số này. Phân tích cho thấy cả định vị lẫn điểm tin cậy đều quan trọng. Không chỉnh ngưỡng trên test. [Chi tiết theo kích thước](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_trial_20261212T221109Z_jsow0ye4/yolo11n/sizes_validation.json)

## Kiểm tra tác động thật

Trong 5 epoch, A và C có tổng cộng 3.060 lượt ảnh, mỗi epoch đủ 612 ảnh khác nhau. B và D cũng có 3.060 lượt ảnh, tổng số ảnh khác nhau **tính riêng rồi cộng theo epoch** là 1.931, trung bình 386,2 ảnh/epoch. G2 đi qua trình nạp 1.162 lần thay cho 725. Cách lấy mẫu dựa trên tần suất ảnh có lớp trong train, lấy trọng số cao nhất khi có nhiều lớp và chặn ở 3 lần/ảnh, mỗi nhóm tối đa số ảnh gốc trong nhóm cộng 2.

C có 2.260 lần thay đổi pixel thật và 800 lần loại phép biến đổi. D tương ứng 2.203 và 857. Ảnh, khung thật và tọa độ bỏ qua dùng chung phép biến đổi. Nếu một vùng mất trên 10% diện tích khung bao do cắt biên, trả ảnh và tọa độ ban đầu. [Ví dụ G2, G1 và vùng bỏ qua](../outputs/train/v3_C_yolo11n_policenta_void_3class_v3_trial_20261212T220805Z_i3429os7/yolo11n/policy/G2.png) · [Thứ tự và tham số lượt D, epoch 1](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_trial_20261212T221109Z_jsow0ye4/yolo11n/policy/epoch-001.json)

## Kiểm tra độ phân giải

[Lượt D 960 px](../outputs/train/v3_D_yolo11n_policenta_void_3class_v3_trial_20261212T221427Z_nt770nez/validation_results.json) dùng 960 px cho cả train và suy luận. Cùng 765 bước và cùng phương pháp lấy mẫu. G1 hẹp tăng từ 126 lên 131 trong 216 khung. G2 vẫn 0/43. G1 báo nhầm tăng từ 174 lên 229, F1 giảm từ 52,33% xuống 50,07% và mAP50–95 giảm từ 14,54% xuống 14,00%. Ảnh gốc 416 × 416 giới hạn chi tiết có thể khôi phục. Giữ 640 px cho ba YOLO trong bảng chính. Chưa thử chia ô hoặc kiến trúc khác.
