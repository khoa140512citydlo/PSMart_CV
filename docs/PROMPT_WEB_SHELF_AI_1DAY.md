# Prompt triển khai PS MART Shelf AI trong một ngày

Hãy trực tiếp triển khai, chạy, kiểm thử và bàn giao phiên bản web phục vụ bảo vệ đồ án **“Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng”**. Làm việc trong workspace hiện tại. Dùng tiếng Việt có dấu trên giao diện, tài liệu và khi báo tiến độ. Nếu được giao thực hiện tệp này, hãy viết mã và sửa lỗi đến khi luồng chính chạy được. Không dừng ở bản kế hoạch.

## 1. Kết quả cần trình diễn

Người dùng chọn hoặc chụp ảnh, nhận dự đoán thật, rà G1, lưu một lượt theo mã kệ, mở lại sau khi tải lại trang, đối chiếu hai lần kiểm tra và in phiếu. Sau đó người trình bày mở kết quả thực nghiệm để giải thích vì sao chọn mô hình và giới hạn của hệ thống.

Đây là **giám sát định kỳ bằng ảnh**. Trong một ngày, ưu tiên hoàn thiện luồng trên. Không làm đăng nhập, đăng ký, phân quyền, trang giới thiệu, quản lý tồn kho, nhận diện SKU, camera liên tục, biểu đồ doanh thu, chế độ tối hay huấn luyện thêm. Mã kệ là thông tin người dùng nhập để gom lịch sử. Hệ thống chưa tự xác minh danh tính kệ hoặc vị trí sản phẩm.

## 2. Kế hoạch 8 giờ

Đây là ngân sách dự kiến, có thể hoàn thành sớm hơn. Sau từng phần, tự chạy thử và ghi lại kết quả. Ưu tiên làm cho một lượt lưu và mở lại được trước khi trau chuốt các màn hình còn lại.

| Thứ tự | Thời lượng | Công việc | Điều kiện chuyển bước |
|---|---:|---|---|
| 1 | 30 phút | Kiểm tra bản đang chạy, khóa dữ liệu, API, giao diện và kiểm thử cũ | Có ảnh chụp trước sửa, biết lệnh chạy và cách quay lại bản cũ |
| 2 | 60 phút | Tạo bản web mới, hoàn thiện màn hình kiểm tra, chụp và chọn ảnh | Ảnh P087 chạy thật, khung đúng vị trí, đổi mô hình và phiên bản được |
| 3 | 120 phút | Lưu chủ động, lịch sử SQLite, xem lại và xóa từng lượt | Khởi động lại vẫn xem đúng ảnh, khung và kết quả rà G1, không chạy lại AI |
| 4 | 75 phút | So sánh hai lượt cùng mã kệ | Hiển thị hai ảnh và điều kiện nhận diện, xử lý được trường hợp không đủ dữ liệu |
| 5 | 45 phút | Phiếu kiểm tra có thể in hoặc lưu PDF | Bản in đọc được, đúng lượt, xử lý được kết quả 0 khung |
| 6 | 45 phút | Làm rõ baseline, giảm thao tác và hoàn thiện bố cục | Người xem phân biệt được so sánh mô hình, so sánh theo thời gian và số đo thực nghiệm |
| 7 | 105 phút | Kiểm thử, sửa lỗi, chụp minh chứng, tập demo và bàn giao | Có lệnh chạy, URL đã mở thử, kết quả kiểm thử và danh sách giới hạn |

Nếu chậm, bỏ hiệu ứng, lọc nâng cao, thống kê phụ và phóng to đồng bộ trước. Giữ tối thiểu danh sách lịch sử, hai ảnh cạnh nhau hoặc chuyển qua lại trên màn hình nhỏ, phiếu in cơ bản và phần giải thích baseline. Dành trọn phần cuối cho kiểm thử. Gặp trở ngại ở một tính năng thì tiếp tục các phần độc lập, ghi rõ phần còn thiếu. Không thay chức năng chưa chạy bằng nút giả hay kết quả dựng sẵn.

## 3. Đọc dự án và bảo toàn bằng chứng

- Đọc [AGENTS.md](../AGENTS.md), [hướng dẫn V3.1](POLICENTA_V31_RUNBOOK.md), [kết quả V3.1](POLICENTA_V31_RESULTS.md) và phần V3/V3.1 của [hướng dẫn web](WEB_DEMO.md). Xem [máy chủ hai phiên bản](../src/psmart/v31/web.py), [bộ nhận diện](../src/psmart/web_demo.py), [giao diện](../templates/web_demo/index.html), [mã giao diện](../templates/web_demo/static/), [kiểm thử](../tests/) và [kịch bản Chrome](../scripts/web-v31-check.mjs). Tài liệu G1–G5 thuộc V2 chỉ để tra cứu lịch sử.
- Dùng workspace thật trên ổ D, môi trường `.venv`, [launcher](../scripts/project-python.ps1) và bootstrap của dự án trước khi nạp thư viện nặng. Giữ runtime, cache, dữ liệu thử và ảnh chụp kiểm thử trong workspace. Không cài framework mới nếu FastAPI, SQLite, HTML, CSS và JavaScript hiện có đáp ứng được.
- Giữ nguyên một bộ `policenta_void_3class_v3`, các nhãn, vùng bỏ qua, ảnh mẫu validation, toàn bộ V2/V3/V3.1, checkpoint, ngưỡng và số đo. **Không tạo hay sửa Void, không ghi quyết định rà vào nhãn, không train, không suy luận lại trên test, không thay khóa cũ.** Dùng kết quả đã công bố cho biểu đồ.
- Kiểm tra [danh mục bàn giao V3.1](../outputs/experiments/policenta_v31_01/handoff.json) và [bằng chứng cần bảo toàn](../outputs/experiments/policenta_v31_01/protected.json). Nhiều tệp web, kể cả template và README, đã được ghi mã băm. Tạo module mới, ví dụ `src/psmart/shelf_monitor.py`, và giao diện mới trong `templates/shelf_monitor/`. Tái sử dụng mã cũ ở chế độ chỉ đọc, chỉ tách những tệp cần thay đổi. Lưu tài liệu và kiểm thử mới ở đường dẫn riêng. Không cập nhật hash để hợp thức hóa thay đổi.
- Ưu tiên dùng lại ứng dụng FastAPI hai phiên bản và vòng đời nạp mô hình hiện có. Nếu gắn ứng dụng cũ ở đường dẫn gốc, đặt route mới và tài nguyên của giao diện mới trước route bắt mọi đường dẫn. Kiểm tra vòng đời khởi động, tránh nạp hai bản của cùng mô hình trong một máy chủ. Không để máy chủ cũ vô tình trả giao diện mới hoặc ngược lại.
- Giữ nguyên SSDLite320, YOLO11n, YOLO11s, YOLO26n. Dùng `/api/versions` và API trạng thái để chọn mặc định. Với hồ sơ hiện tại, YOLO11n được chọn theo validation. V3 dùng `/api/…`, V3.1 dùng `/v31/api/…` cho mô hình, nhận diện và báo cáo. Ảnh mẫu và nhãn tham chiếu dùng API chung. Khi mô hình thiếu hoặc chưa xác minh, báo rõ và không tự tráo sang mô hình khác.

## 4. Hướng thiết kế và mẫu Figma

Áp dụng các skill `design-taste-frontend`, `ui-ux-pro-max`, `unslop` đã cài. Chủ động chọn chi tiết và triển khai trong phạm vi này. Nếu thiếu một skill, dùng các tiêu chí bên dưới. Không cần đợi thiết kế Figma mới. Tài liệu bên ngoài chỉ dùng làm tham khảo thị giác.

| Mẫu | Chi tiết áp dụng cho PS MART |
|---|---|
| [Purity UI Dashboard trên Figma](https://www.figma.com/community/file/1020707462188017225/purity-ui-dashboard-chakra-ui-dashboard/) · [Trang tác giả](https://www.creative-tim.com/product/purity-ui-dashboard) | Hướng chính cho điều hướng gọn, nền sáng, phân cấp tiêu đề và khoảng cách. Giữ màu xanh đậm của PS MART. |
| [CRM Dashboard Customers List trên Figma](https://www.figma.com/community/file/1146467298668328949/crm-dashboard-customers-list/) · [Thư viện Figma](https://www.figma.com/templates/dashboard-designs/) | Dùng cách trình bày danh sách, bộ lọc và trạng thái cho lịch sử. Mỗi dòng bắt đầu bằng ảnh nhỏ của chính kệ đã lưu. |
| [Car Cheq của Dotera](https://www.dotera.co/case-studies/car-cheq-inspection-ui) | Xem quy trình kiểm tra bằng ảnh, chọn điểm cần xem, lưu bằng chứng và đọc báo cáo trên điện thoại. Đây là trang giới thiệu dự án thiết kế bằng Figma. |

Chỉ tham khảo bố cục và cách tương tác. Không sao chép nguyên mẫu, tải tài sản chưa rõ quyền sử dụng hoặc đưa ảnh dự án lên dịch vụ thiết kế. Nếu không mở được tệp Community, tiếp tục theo hướng này.

- Mở thẳng **Kiểm tra kệ**. Điều hướng chính gồm **Kiểm tra kệ**, **Lịch sử**, **Đối chiếu mô hình**, **Thực nghiệm**. Đặt **So sánh hai lần kiểm tra** trong Lịch sử. Giữ được các liên kết cũ, phiên bản đang chọn và nút quay lại trình duyệt.
- Ở màn hình máy tính, dành khoảng hai phần ba bề ngang làm việc cho ảnh đúng tỷ lệ. Bên phải là mô hình, tổng vùng theo lớp, danh sách có ảnh cắt và thao tác rà. Vùng đang chọn trên ảnh, ảnh cắt và dòng tương ứng dùng cùng số thứ tự. Đặt **Lưu lượt kiểm tra** cạnh kết quả đang xem. Tránh để số liệu tổng quan đẩy ảnh xuống dưới màn hình.
- Trên điện thoại, đưa ảnh lên trước, thu gọn danh sách vùng, đặt thao tác chính trong tầm tay. Cỡ vùng bấm tối thiểu 44 × 44 px. Bảng dài chuyển thành danh sách hoặc cuộn trong khung. Không làm cả trang tràn ngang. Hiển thị trạng thái focus khi dùng bàn phím. Dùng chữ có dấu, biểu tượng cùng bộ, số căn thẳng cột và nhãn chữ đi kèm màu.
- Giữ màu G1 hổ phách, G2 xanh lam và G3 xanh lá theo giao diện đang có. Ưu tiên ảnh thật, đường viền rõ và bố cục gọn. Tránh nền trang trí, hiệu ứng che hình, thẻ số liệu lặp và số liệu giả.

## 5. Luồng làm việc cần triển khai

### 5.1. Nhận diện và rà ảnh

1. Giữ tải ảnh, kéo thả, thư viện validation, tìm mã P087, ảnh gốc, nhãn tham chiếu, zoom, chọn khung và đối chiếu các mô hình trên cùng ảnh. Khi đổi ảnh, mô hình hay V3/V3.1, bỏ phản hồi đến muộn. Không dùng kết quả rà của phiên bản khác.
2. Web đã có đầu vào tệp `capture="environment"`. Làm rõ **Chụp ảnh** và **Chọn từ máy** trên thiết bị hỗ trợ. Nếu camera không dùng được, chọn tệp vẫn hoạt động. Giữ JPG, PNG, WebP tĩnh, tối đa 12 MiB, 24 triệu pixel, cạnh ngắn tối thiểu 32 px. Kiểm tra EXIF, ảnh hỏng, quá lớn và định dạng chưa hỗ trợ như HEIC. Hướng dẫn chọn tệp khác bằng tiếng Việt. Giữ máy chủ trên localhost, không tự mở mạng ngoài để thử điện thoại.
3. Chỉ **G1 Trống thật** được đánh dấu **Cần kiểm tra**, **Báo nhầm** hoặc **Hoàn tác**. **G2 Hở giữa** và **G3 Hở trên** để tham khảo. Số thứ tự khung chỉ có nghĩa trong một kết quả. Không đồng nhất điểm tin cậy với độ chính xác của mô hình.
4. Tách rõ chưa có ảnh, đang chạy, lỗi, không có khung khớp bộ lọc, kết quả hợp lệ không có G1 và kết quả 0 khung. Khi không có G1 dùng “Chưa phát hiện vùng trống G1”. Không khẳng định kệ đầy, hết hàng, sai SKU hay suy ra tỷ lệ tồn kho từ khung. Nhắc người dùng kiểm tra thủ công ảnh mờ, góc nghiêng hoặc có vật che.

### 5.2. Lưu và mở lại lịch sử

- Mặc định chỉ xử lý trong bộ nhớ. Bấm **Lưu lượt kiểm tra** mới mở phần nhập mã kệ bắt buộc và ghi chú tùy chọn. Cho biết ảnh và kết quả sẽ lưu cục bộ trên máy chạy ứng dụng, có thể xóa. Cập nhật cả trợ giúp và chú thích trên màn hình. Hủy không ghi dữ liệu. Không gửi ảnh ra ngoài.
- Chỉ lưu một kết quả đã hoàn tất của đúng ảnh, mô hình và phiên bản đang chọn. Giữ toàn bộ khung kể cả khi đang lọc. Chặn lưu khi đang chạy hoặc có lỗi. Vẫn lưu được kết quả thật có 0 khung. Bấm hai lần hoặc thử lại cùng yêu cầu không tạo bản ghi trùng. Đổi mô hình, chạy đối chiếu bốn mô hình hay mở ảnh mẫu không tự sinh lịch sử.
- Dùng SQLite trong `runtime/shelf_monitor/` dưới gốc dự án. Ưu tiên lưu ảnh xem lại đúng chiều và dữ liệu lượt trong cùng giao dịch. Không lưu ảnh vào Git, dữ liệu huấn luyện hoặc thư mục tĩnh công khai. Dùng mã lượt do máy chủ sinh. Kiểm tra đầu vào, giới hạn dung lượng, câu lệnh SQL có tham số và hiển thị ghi chú dưới dạng văn bản.
- Mỗi lượt gồm mã lượt, mã kệ, thời điểm kiểm tra do hệ thống ghi nhận, nguồn ảnh, mã mẫu nếu có, ảnh xem lại, kích thước, phiên bản huấn luyện, mô hình, ngưỡng gốc, thời gian suy luận nếu có, các khung theo tọa độ ảnh đúng chiều, lớp, điểm, quyết định G1 và ghi chú. Gắn dữ liệu lưu với kết quả thật từ máy chủ, ví dụ bằng mã kết quả tạm có thời hạn trong bộ nhớ. Nếu hết hạn hoặc đổi ảnh thì yêu cầu phân tích lại thay vì ghép nhầm. Không chạy suy luận thêm chỉ để lưu.
- Lịch sử xếp mới trước, lọc theo mã kệ, có ảnh nhỏ, thời gian, mô hình, số G1 và số vùng đang cần kiểm tra. Dùng giờ Việt Nam khi hiển thị. Khi rỗng, hiển thị cách tạo lượt đầu tiên. Xem chi tiết từ dữ liệu đã lưu, kể cả sau khi tải lại trang hoặc khởi động lại máy chủ. Cho xóa từng lượt sau khi xác nhận, kể cả ảnh liên quan. Không xóa dữ liệu nguồn.
- Nếu cho phép lưu ảnh mẫu, ghi rõ **Minh họa Policenta** và tách khỏi lượt kiểm tra thực. Không biến ảnh mẫu thành dữ liệu cửa hàng. Không tạo lịch sử trình diễn tự động.

### 5.3. So sánh hai thời điểm

Từ lịch sử, chọn hai lượt khác nhau cùng mã kệ và cùng loại nguồn. Sắp theo thời gian, ghi **Lần trước** và **Lần sau**. Nếu chỉ có thời gian lưu, ghi đúng là thời gian lưu. Đặt hai ảnh cạnh nhau, mỗi ảnh có lớp khung của chính nó. Ghi mã kệ, thời điểm, mô hình, phiên bản, ngưỡng, số G1 dự đoán và số G1 người rà đánh dấu cần kiểm tra. Trên màn hình hẹp cho đổi qua lại mà vẫn thấy thông tin hai lượt.

Nếu thiếu lượt thứ hai, khác mã kệ hoặc cùng một lượt, giải thích ngay điều kiện còn thiếu. Khi khác mô hình, phiên bản hoặc ngưỡng, hiển thị cảnh báo và chỉ cho xem đối chiếu trực quan. Ảnh chụp lại cùng tệp phải được nhận biết hoặc ghi rõ khi dùng để thử. Không lấy hai cảnh Policenta bất kỳ để giả làm cùng kệ. Nếu không có cặp ảnh thật, kiểm thử thao tác bằng dữ liệu thử tách biệt và công bố giới hạn.

Hai ảnh chưa được căn chỉnh hình học. Không tự nối khung theo số thứ tự hoặc tọa độ, không vẽ lớp chồng giả, không kết luận một vị trí đã được bổ sung chỉ vì số G1 giảm. Giữ chức năng đối chiếu nhiều mô hình trên **một ảnh** độc lập với chức năng này.

### 5.4. Phiếu kiểm tra và giải thích baseline

- Thêm **In phiếu / Lưu PDF** từ chi tiết lượt bằng giao diện in của trình duyệt và CSS A4. Phiếu có mã kệ, thời điểm, nguồn, ảnh đúng chiều có khung, mô hình, phiên bản, ngưỡng, số vùng từng lớp, bảng quyết định G1, ghi chú và giới hạn diễn giải. Ẩn thanh điều hướng, không cắt ảnh hoặc chữ. Kiểm tra cả lượt 0 khung. Giữ xuất CSV hiện tại và PDF thực nghiệm riêng.
- Giữ các biểu đồ và số liệu từ API. Bổ sung phần **Cách đọc kết quả** ngắn cạnh biểu đồ. SSDLite320 là mốc so sánh detector. E0 là mốc huấn luyện lại. E0 → E2a dùng validation. V3 → V3.1 dùng test lịch sử. Không trộn trung bình ba seed với bảng bốn mô hình seed 42. YOLO11n được chọn theo validation trước khi mở test.
- Cho thấy TP, FP, FN, Recall G1, Recall G1 hẹp và mAP50–95 bằng nhãn số trực tiếp hoặc bảng. Giải thích được đánh đổi giữa báo nhầm và bỏ sót. Tính chênh lệch điểm phần trăm từ giá trị chưa làm tròn. Thiếu số đo phải ghi “Chưa xác định”. Không coi mAP là tỷ lệ ảnh nhận đúng, không gộp dữ liệu lịch sử người dùng vào số liệu nghiên cứu.
- Mốc kiểm tra giao diện từ [báo cáo đã khóa](POLICENTA_V31_RESULTS.md) là YOLO11s tăng từ 181 lên 206 G1 đúng và từ 57 lên 97 báo nhầm trên cùng test. Dùng các số này để kiểm chứng, không ghi cứng vào giao diện.

## 6. Kiểm thử và bàn giao trong ngày

Chạy lệnh tại gốc workspace. Dùng cổng 8767 cho bản mới để tránh nhầm với web V3/V3.1 cũ trên 8765. Nếu cổng bận, chọn cổng trống và sửa hướng dẫn theo lệnh thật đã thử. Không dừng tiến trình khác. Ví dụ dưới đây giả định đã tạo module mới theo tên đề xuất.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.shelf_monitor --port 8767 --device auto
```

Trong PowerShell thứ hai, chạy lại bộ kiểm thử cũ và mới. Dùng kịch bản trình duyệt sẵn có cho các luồng tương thích. Thêm một kịch bản riêng cho phần mới. Không sửa giảm điều kiện kiểm thử cũ để lấy kết quả đạt.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m unittest discover -s tests
$env:TEMP = (Resolve-Path '.cache/tmp').Path
$env:TMP = $env:TEMP
node scripts/web-v31-check.mjs 8767
```

**Điều kiện nghiệm thu**

- [ ] Dùng ảnh validation P087 với bốn mô hình trên V3 và V3.1. Đổi nhanh ảnh hoặc phiên bản vẫn đúng ngưỡng, khung và quyết định. Kiểm tra thêm ảnh tải lên, lỗi tệp, thiếu mô hình và kết quả 0 khung. Nếu dùng dữ liệu giả lập trong kiểm thử, chỉ dùng trong môi trường thử và ghi rõ.
- [ ] Không bấm lưu thì không có bản ghi hoặc ảnh lưu lâu dài. Lưu, bấm lặp, tải lại, khởi động lại, xem lại khi mô hình không sẵn sàng, hủy xóa và xác nhận xóa đều đúng. Kiểm tra lỗi lưu không tạo bản ghi dở. Dùng cơ sở dữ liệu thử riêng.
- [ ] Kiểm tra đủ hai lượt cùng kệ, thiếu lượt, khác kệ và khác cấu hình. Mở bản in và kiểm tra PDF xuất thử. Đối chiếu một phép tính baseline với dữ liệu gốc.
- [ ] Mở bằng trình duyệt ở 1440 × 900, 1366 × 768 và 390 × 844. Kiểm tra điều hướng, focus, nhãn sát mép, cuộn, zoom, ảnh đúng chiều và không lỗi JavaScript. Lưu ảnh minh chứng trước/sau bằng ảnh công khai trong thư mục mới dưới `outputs/web_demo/`. Phân biệt kiểm thử khung nhìn điện thoại với camera trên điện thoại thật.
- [ ] Đối chiếu mã băm trước/sau của các tệp bằng chứng cũ, bảo đảm không thay đổi. Xác minh không phát sinh train hoặc chấm test. Kiểm tra URL mới thật sự hiển thị **Lưu lượt kiểm tra** và **Lịch sử**. Sửa và chạy lại các ca lỗi trong phạm vi.

Tạo một hướng dẫn vận hành ngắn mới trong `docs/`. Bàn giao URL và lệnh khởi động đã chạy thành công, nơi lưu dữ liệu, cách xóa một lượt, cách quay lại web cũ, số kiểm thử đạt/lỗi/bỏ qua, ảnh minh chứng và giới hạn còn lại. Không tuyên bố hoàn tất các việc chưa kiểm chứng.

**Kịch bản bảo vệ 90 giây** — 25 giây chọn ảnh, chạy YOLO11n và rà một khung G1. 20 giây lưu rồi mở lại trong lịch sử. 20 giây so sánh với lượt trước cùng kệ nếu có cặp ảnh hợp lệ và mở phiếu in. 25 giây cuối chuyển sang đối chứng mô hình, giải thích một đánh đổi giữa phát hiện đúng và báo nhầm. Nếu chỉ có ảnh mẫu, công bố rõ nguồn và minh họa đối chiếu mô hình trên cùng ảnh thay cho kết luận về biến động theo thời gian.
