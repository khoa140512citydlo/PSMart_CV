# Nâng cấp web PS MART Shelf AI

Hãy trực tiếp thiết kế lại, lập trình, chạy và kiểm thử web trong workspace hiện tại. Bạn chịu trách nhiệm cả trải nghiệm sử dụng, giao diện, độ đúng của khung nhận diện và cách trình bày số liệu cho buổi bảo vệ đồ án Thị giác máy tính. Hoàn thành các thay đổi trong mã nguồn, tự kiểm tra bằng trình duyệt và sửa các lỗi tìm được. Giao diện dùng tiếng Việt có dấu.

## Điều người xem phải làm được

Trong một lần demo, tôi muốn chọn ảnh P087, nhận diện bằng YOLO11n, chọn một khe hẹp trên kệ, chuyển sang YOLO26n nếu đã sẵn sàng và nhìn đúng vị trí đó để xem hai mô hình khác nhau thế nào. Tiếp theo tôi muốn mở kết quả trên cả tập test để trả lời mô hình nào ít bỏ sót G1 hơn, mô hình nào ít báo nhầm hơn và đánh đổi về tốc độ ra sao. Người xem phải nhận ra ngay đâu là dự đoán, đâu là nhãn tham chiếu và đâu là quyết định của người rà.

Đọc AGENTS.md, docs/WEB_DEMO.md, docs/EXPERIMENTS.md, src/psmart/web_demo.py, src/psmart/detection_metrics.py, src/psmart/plot_baseline_comparison.py, templates/web_demo và tests/test_web_demo.py. Chạy bản hiện tại, xem các màn hình trên desktop và điện thoại. Chụp lại trước khi sửa, chỉ ra các trở ngại cụ thể. Dùng các skill design-taste-frontend, ui-ux-pro-max và unslop đã cài, chọn hướng phù hợp với ứng dụng kiểm tra ảnh. Tự quyết định chi tiết thiết kế và triển khai ngay trong phạm vi dưới đây.

## Bố cục và bản sắc

- Giữ tên PS MART Shelf AI. Hãy thiết kế như một bàn làm việc để soi ảnh kệ ở siêu thị. Điểm nhận diện riêng là một khung chọn có số thứ tự liên kết với ảnh cắt cận cảnh của chính vị trí đó. Ảnh thật của kệ là phần nhìn quan trọng nhất.
- Thay phần tiêu đề xanh chiếm nhiều chiều cao bằng thanh điều hướng gọn có ba mục “Kiểm tra kệ”, “Đối chiếu ảnh”, “Kết quả thực nghiệm”. Mỗi mục có trạng thái đang chọn, mở trực tiếp bằng URL và dùng được nút quay lại. Chuyển mục vẫn giữ ảnh, mô hình và phần đang rà trong phiên.
- Ở 1440 × 900, dành khoảng hai phần ba chiều rộng cho ảnh trên nền than chì phẳng. Cột bên phải dành cho bộ chọn mô hình và danh sách vùng. Luôn thấy thao tác đổi ảnh, tên mô hình và khung đang chọn khi cuộn danh sách. Khi chưa có ảnh, đưa “Tải ảnh kệ” và “Thử ảnh mẫu” vào tầm mắt. Nếu đã có ảnh mẫu minh họa thì ghi rõ nguồn và trạng thái chưa phân tích.
- Dùng nền sáng trung tính, màu xanh lục đậm của thương hiệu cho hành động chính, màu hổ phách cho G1. Giữ màu từng lớp nhất quán ở mọi màn hình, kèm mã chữ hoặc nét viền phân biệt. Dùng lưới 4/8 px, chữ hỗ trợ tiếng Việt, số căn cột, biểu tượng cùng bộ, đường phân cách mảnh. Giảm các lớp thẻ lồng nhau, tiêu đề quá lớn, nền trang trí và hiệu ứng liên tục. Chuyển động ngắn chỉ để giải thích thay đổi trạng thái.
- Trên điện thoại, đặt ảnh trước, điều khiển vừa tầm ngón tay, danh sách vùng ở ngăn có thể thu gọn. Cho phép chuyển nhanh giữa hai mô hình tại cùng vị trí. Người dùng không phải cuộn qua nhiều ảnh để đối chiếu và vẫn có thể cuộn trang khi không thao tác trên ảnh.

## 1. Kiểm tra kệ

- Giữ chọn tệp, kéo thả, chụp qua đầu vào tệp trên thiết bị hỗ trợ, cùng các giới hạn định dạng và kích thước từ backend. Xoay đúng EXIF. Thư viện lấy toàn bộ mẫu validation từ API, hiện có 197 ảnh Policenta, tìm theo mã hoặc tên, phân trang, giữ vị trí khi mở lại. Không đưa ảnh test vào thư viện. Ảnh tải lên chỉ xử lý trong bộ nhớ.
- Lấy danh sách mô hình, trạng thái và ngưỡng thật từ API. Hỗ trợ SSDLite320, YOLO11n, YOLO11s và YOLO26n khi đủ checkpoint đã huấn luyện. Mô hình thiếu dữ liệu phải ghi “Chưa sẵn sàng” hoặc ẩn theo phản hồi API. Giữ mô hình mặc định theo cấu hình hiện tại. Đổi mô hình trên cùng ảnh chỉ chạy phần còn thiếu của phiên. Bỏ kết quả trả về trễ nếu người dùng đã đổi ảnh hoặc chọn mô hình khác.
- Trình xem cho phép phóng to tại con trỏ, kéo, thu phóng bằng cảm ứng, vừa khung, toàn màn hình, bật tắt hộp và giữ phím để nhìn ảnh gốc. Dùng chung phép biến đổi tọa độ cho ảnh và lớp khung, kể cả khi ảnh có viền trống do co vừa màn hình. Không cắt méo ảnh. Nhãn sát rìa phải đọc được, hạn chế che các khe nhỏ và nhãn đè lên nhau.
- Mỗi vùng có số ổn định dù sắp xếp hay lọc, ảnh cắt có ngữ cảnh từ ảnh gốc, mã G1–G5, tên và độ tin cậy. Chọn trên ảnh sẽ cuộn đến dòng tương ứng. Chọn dòng sẽ đưa khung vào tầm nhìn và làm mờ các khung còn lại. Có nút chuyển vùng trước/sau và trở về toàn kệ. Không đánh đồng số thứ tự giữa hai mô hình.
- Giữ đúng năm lớp G1 Trống thật, G2 Hở giữa, G3 Hở trên, G4 Nghi vơi, G5 Nghi vơi sâu. Cho chọn nhiều nhóm, lọc trạng thái G1, sắp theo vị trí hoặc điểm. Hiện rõ số đang thấy trên tổng số. Nếu có thanh lọc độ tin cậy, thanh này chỉ ẩn bớt dự đoán đã trả về, có nút đặt lại và không thay đổi ngưỡng đánh giá.
- Chỉ G1 có thao tác “Cần kiểm tra”, “Báo nhầm”, “Hoàn tác”. Lưu quyết định tạm theo ảnh và mô hình trong bộ nhớ của phiên, không sửa nhãn dữ liệu. Phân biệt “Chưa phát hiện vùng trống”, “Không có vùng khớp bộ lọc”, lỗi đọc ảnh và lỗi mô hình. Không suy ra kệ đầy, tồn kho, số sản phẩm còn lại hay phần trăm diện tích trống.

## 2. Đối chiếu ảnh

Ca nghiệm thu quan trọng là P087 với YOLO26n. Ở checkpoint hiện tại có hai dự đoán G1 gần như trùng nhau và hai dự đoán G3, G4 có cùng tọa độ. Khi người dùng bấm vào vùng chồng lấn, cho chọn từng khung bằng danh sách nhỏ có mã, điểm và ảnh cắt, đưa khung đang chọn lên trước. Hiển thị “Khung G1” để tránh hiểu nhầm thành số vị trí riêng biệt. Giữ nguyên tất cả dự đoán gốc. Không tự gộp, xóa hoặc sửa kết quả đánh giá. Dữ liệu hiển thị phải lấy động từ API.

- Cho chọn hai mô hình đặt cạnh nhau hoặc xem tất cả theo lưới thích ứng, 2 × 2 khi có bốn mô hình. Đồng bộ zoom, kéo, bộ lọc và điểm soi theo tọa độ ảnh gốc. Khi chọn một vùng, hiển thị các ảnh cắt tại cùng tọa độ cho mọi mô hình, kể cả mô hình không có khung ở vị trí này. Thêm chế độ chuyển nhanh A/B trên một ảnh, dùng được bằng bàn phím và cảm ứng.
- Hiển thị số G1, tổng số vùng, ngưỡng riêng và thời gian lượt này. Chạy lần lượt trên GPU nếu cần. Hiện kết quả ngay khi từng mô hình hoàn tất, cho thử lại riêng mô hình lỗi. Giữ kết quả thành công. Không suy ra mô hình chính xác hơn từ số khung nhiều hơn hay điểm tự tin cao hơn.
- Với ảnh mẫu có nhãn đối chiếu, thêm lớp “Nhãn tham chiếu” bật theo yêu cầu, phân biệt bằng nét đứt và chú giải. Lấy từ đúng manifest validation Policenta G1–G5, chỉ dùng các Void có sẵn, thể hiện vùng bỏ qua và ảnh không chấm. Dùng logic ghép của bộ đánh giá dự án nếu hiển thị đúng, nhầm lớp, báo nhầm hoặc bỏ sót. Không tự tạo thêm Void. Ẩn chức năng này với ảnh người dùng tải lên.

## 3. Kết quả thực nghiệm

- Đưa một bảng so sánh có thể sắp xếp và các biểu đồ tương tác vào web. Chọn mốc mặc định SSDLite320, cho đổi sang YOLO11n để đối chiếu YOLO26n. Hiển thị chênh lệch tỷ lệ bằng điểm phần trăm, số lỗi bằng số khung, độ trễ bằng ms. Có chú giải ngắn theo ngôn ngữ dễ hiểu, chiều tốt hơn và cỡ mẫu. Dùng bảng số thay thế khi biểu đồ không đọc được.
- Giữ sáu chủ đề gồm tổng quan, Precision/Recall/F1 và mAP50, mAP50–95, kết quả từng lớp, đúng/báo nhầm/bỏ sót G1, ma trận nhầm lẫn và tốc độ. Nhấn mạnh Recall G1 hẹp kèm tử số và mẫu số. Nêu rõ phạm vi các cặp được ghép trong ma trận. Tách tốc độ trung vị và p90 trên 40 ảnh validation khỏi thời gian một lần chạy web. Giữ tải PNG và PDF.
- Nếu cần API số liệu, thêm endpoint chỉ đọc, trả các trường đã cho phép từ kết quả đã xác minh. Kiểm tra cùng phiên bản dữ liệu, tập ảnh, checkpoint và ngưỡng đã chọn trên validation. Ghi nguồn, cấu hình ảnh đầu vào, điều kiện đo và các trường còn thiếu. Chỉ thêm YOLO26n vào phép so sánh nào có đủ số đo hợp lệ. Nếu chỉ có ba mô hình đã đo, vẫn hiển thị bảng ba mô hình. Thiếu dữ liệu ghi “Chưa đo”, không thay bằng 0 hoặc sao chép số của mô hình khác.
- Phân biệt kết quả một ảnh, kết quả thử nghiệm trên Policenta và khả năng ứng dụng tại cửa hàng. Không dùng test để chỉnh ngưỡng hay chọn lại checkpoint. Không huấn luyện hoặc đổi dữ liệu trong công việc giao diện này.

## Kỹ thuật và nghiệm thu

Giữ FastAPI và HTML/CSS/JavaScript hiện có, chia thành mô-đun khi có lợi. Tận dụng API thật, bổ sung API hẹp khi cần. Không đổi framework chỉ để làm đẹp. Không gửi ảnh hay dữ liệu ra ngoài, không lưu ảnh vào localStorage. Tài nguyên chạy cục bộ trong workspace trên D, dùng scripts/project-python.ps1 và .venv của dự án. Không ghi đè bằng chứng cũ.

Tự chạy các kiểm tra sau và sửa lỗi trước khi bàn giao.

1. Thử trình duyệt thật ở 1440, 1024, 768, 390 và 320 px. Kiểm tra ảnh ngang, dọc, ảnh EXIF, khe sát biên, zoom và đổi kích thước cửa sổ. Khung bám đúng vùng, trang không tràn ngang, chữ không bị cắt. Vùng chạm ít nhất 44 × 44 px, tương phản chữ thường tối thiểu 4,5:1, Tab và Escape hoạt động, focus rõ, hỗ trợ giảm chuyển động.
2. Chạy luồng P087 ở đầu prompt, thử thêm P041 và một ảnh tải lên. Kiểm tra đổi mô hình liên tục, chọn nhiều lớp, xác nhận rồi hoàn tác, quay lại ảnh gốc, lỗi ảnh, lọc rỗng và một mô hình chưa sẵn sàng. Không sử dụng số khung cố định làm kết quả giả. So sánh tọa độ hiển thị với dữ liệu API.
3. Đối chiếu từng số trong bảng và biểu đồ với tệp nguồn. Thử cả trường hợp ba và bốn mô hình nếu có checkpoint. Chạy test Python liên quan và kiểm tra lỗi JavaScript. Ghi rõ phần nào chỉ mô phỏng trong unit test, phần nào đã chạy với model thật, phần nào chưa xác minh trên thiết bị thật.
4. Cập nhật docs/WEB_DEMO.md. Lưu ảnh chụp trước và sau cho cả ba màn hình ở desktop và mobile vào thư mục mới dưới outputs/web_demo. Mở lại web cục bộ sau khi kiểm tra. Bàn giao URL, các tệp đã sửa, bằng chứng kiểm thử, giới hạn còn lại và kịch bản demo khoảng 60 giây.
