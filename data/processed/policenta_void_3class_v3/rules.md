# Quy tắc V3.1 cố định trước lượt rà

Chỉ xét từng dòng Void của Policenta v15 theo số in trên ảnh cắt và đối chiếu ảnh toàn kệ. Giữ khung và đa giác gốc. Ẩn dự đoán, nhãn phụ và điểm V2. Xét G1 trước, sau đó G2 và G3. Không đủ căn cứ duy nhất thì để ignore. Không nhận diện chỉ bằng màu, độ rộng hay số đo khung.

| Ký hiệu | Kết luận | Căn cứ chính |
|---|---|---|
| 1 | G1 | Mặt đỡ, ray, móc, vách hoặc ô chia lộ rõ tại vị trí bày bị bỏ trống |
| a | G1 | Nhịp sản phẩm cùng tầng bị khuyết nguyên một vị trí bày ở mặt trước |
| 2 | G2 | Hai bên vẫn có sản phẩm, khoảng cách ngang phù hợp nhịp tự nhiên, chưa thấy thiếu vị trí |
| 3 | G3 | Chừa chiều cao trên hàng hiện diện, tương ứng tầng kệ hoặc đỉnh các chồng tương tự |
| u | ignore | Thiếu chi tiết hoặc ranh giới để phân biệt các cách hiểu |
| d | ignore | Hàng lùi sâu, vật che hoặc phản quang làm mặt trước khó xác định |
| l | ignore | Nghi thiếu một lớp xếp chồng, khó phân biệt với hở trên tự nhiên |
| x | excluded_wrong | Rõ ràng chỉ là vật thể hoặc nền ngoài vị trí cần xét, xác nhận không thuộc ba lớp |
| - | không có dòng | Ảnh không có Void gốc, không tự coi là âm |

Ảnh minh họa lưu ở examples.jpg. P742 dòng 1 lộ vách và mặt đỡ của ô rộng, dòng 2 hẹp nhưng vẫn thấy dãy ray bỏ trống, ưu tiên G1. P251 dòng 1 ở giữa hai nhóm bao bì còn bày, cân nhắc G2 khi đối chiếu nhịp các sản phẩm bên cạnh. P203 dòng 1 có khoảng phía trên đỉnh hàng tới tầng kệ, xét G3. P254 dòng 1 nằm trên hộp thấp cạnh chồng cao hơn, có thể thiếu tầng hộp, giữ l. P020 dòng 6 có hàng ở sâu trong kệ, giữ d khi thiếu căn cứ xác nhận mất vị trí. Không suy diễn các dòng còn lại từ ví dụ.
 
G1 Trống thật có ID 0, G2 Hở giữa có ID 1, G3 Hở trên có ID 2. Chỉ G1 đề nghị kiểm tra. Tất cả quyết định của lượt này do tác nhân AI rà ảnh. Không thay thế xác nhận ảnh âm của con người.