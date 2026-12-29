# Policenta V3.1 · Vận hành và kiểm chứng

[Mở web cục bộ](http://127.0.0.1:8765/) · [Báo cáo PDF](../deliverables/v31/baseline_report.pdf) · [Bảng chỉ số](../deliverables/v31/metrics.csv) · [Quy tắc dữ liệu](POLICENTA_V3_DATA.md) · [Yêu cầu thực nghiệm](PROMPT_POLICENTA_V31.md)

**Trạng thái đã khóa.** Sổ `outputs/experiments/policenta_v31_01` ghi nhận 19 lượt huấn luyện hoàn chỉnh, bốn lượt chấm test và bốn bộ số đo độ trễ. Cấu hình chung E2a có ba epoch khởi động tăng dần tốc độ học. YOLO11n được chọn để trình diễn theo mAP50–95 validation. Có thể mở web và xem báo cáo ngay. Không chạy lại train hay test để xem kết quả.

## 1. Mở web

Mở PowerShell tại thư mục gốc dự án trên ổ D. Tất cả lệnh bên dưới dùng [trình khởi chạy của dự án](../scripts/project-python.ps1) để chọn đúng `.venv` và giữ cache, cấu hình, thư mục tạm trong workspace. Nếu máy chủ đã chạy, mở đường dẫn ở đầu trang. Nếu chưa chạy, dùng lệnh sau.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.v31.web --port 8765 --device auto
```

Giữ cửa sổ máy chủ mở trong buổi trình diễn. Dùng `Ctrl+C` trong chính cửa sổ đó để dừng web. Có thể thay `auto` bằng `cpu` để trình diễn trên CPU. Nếu cổng 8765 đã được dùng cho ứng dụng khác, chọn cổng trống và đổi địa chỉ tương ứng.

Kiểm tra [phiên bản sẵn sàng](http://127.0.0.1:8765/api/versions), [trạng thái mô hình V3.1](http://127.0.0.1:8765/v31/api/model) và [bảng thực nghiệm V3.1](http://127.0.0.1:8765/v31/api/study). Trường `ready.v31` phải là `true` trước khi trình diễn kết quả mới. Nếu chỉ thấy V3, kiểm tra đúng cổng và đúng module `src.psmart.v31.web`, rồi kiểm tra bằng chứng ở mục 2. Giữ nguyên phiên bản cũ khi thiếu checkpoint hoặc báo cáo mới không hợp lệ.

Chọn một ảnh mẫu, lần lượt chọn bốn mô hình trên cùng ảnh, đối chiếu nhãn tham chiếu rồi thử tải ảnh riêng. Chỉ G1 gợi ý kiểm tra kệ. G2 là hở giữa và G3 là hở trên. Thiếu dự đoán chưa chứng minh kệ đầy. Ảnh người dùng tải lên không có nhãn tham chiếu để tính điểm.

## 2. Kiểm tra khóa và kết quả đã lưu

Trong một cửa sổ PowerShell khác, cũng tại gốc dự án, khai báo các biến dùng chung. Lệnh `status` liệt kê lượt hoàn thành, số epoch, mAP50–95 validation dạng tỷ lệ và phần cuối nhật ký gần nhất. Lệnh `show` in kế hoạch đã đăng ký.

```powershell
$py = '.\scripts\project-python.ps1'
$reg = 'outputs/experiments/policenta_v31_01'
$db = 'data/processed/policenta_void_3class_v3'
& $py -B -X utf8 -m src.psmart.v31 status
& $py -B -X utf8 -m src.psmart.v31 show
Get-FileHash -Algorithm SHA256 -LiteralPath "$db/lock.json","$reg/plan.json","$reg/pretest_seal.json" | Format-List Path,Hash
```

| Tệp | SHA-256 đã đối chiếu |
|---|---|
| [Khóa dữ liệu V3](../data/processed/policenta_void_3class_v3/lock.json) | `b4ebd0edea08afa3117ca7992d6f3fdd2c4e8fd9820664c3a2495b6066b0225b` |
| [Kế hoạch V3.1](../outputs/experiments/policenta_v31_01/plan.json) | `ef03934ccd89cca3b3238de19ed1df0750f16b80f5ee2ac3eefc4f56536eb6dc` |
| [Khóa trước test V3.1](../outputs/experiments/policenta_v31_01/pretest_seal.json) | `cd02afaf027d505266dbf114866c23e49166d9eaa3d1d1563a27ebcea9766b27` |

Chạy lần lượt hai lệnh xác minh. Lệnh đầu kiểm tra môi trường, dữ liệu, các lượt đã đăng ký và danh mục tệp V2/V3 cần bảo toàn. Lệnh sau tính lại quyết định từ dự đoán **validation đã lưu**, xác minh bốn checkpoint, hồ sơ test và độ trễ. Cả hai đều không huấn luyện hay suy luận lại trên test. Việc đọc toàn bộ tệp có thể mất vài phút.

```powershell
& $py -B -X utf8 -u -m src.psmart.v31 verify
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra hồ sơ phát triển thất bại' }
& $py -B -X utf8 -u -m src.psmart.v31.final verify
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra hồ sơ cuối thất bại' }
```

Nếu sai mã băm, ghi nhận tệp và đối chiếu với bản gốc đã lưu. Không sửa mã băm, xóa hồ sơ hay thay trọng số để vượt kiểm tra. Khi cần kiểm thử phần mềm, chạy riêng bộ kiểm thử sau.

```powershell
& $py -B -X utf8 -m unittest discover -s tests
```

## 3. Tra lượt huấn luyện và bằng chứng

Mỗi lượt hoàn thành có một tệp trỏ đến đúng thư mục và mã băm của `complete.json`. Ví dụ sau tự tìm lượt YOLO11n đã khóa, kể cả khi có nhiều thư mục thử nghiệm cùng tên mô hình.

```powershell
$seal = Get-Content -LiteralPath "$reg/pretest_seal.json" -Raw -Encoding utf8 | ConvertFrom-Json
$name = 'yolo11n'
$item = $seal.models.$name
$run = $item.run
$item | Select-Object label,threshold,checkpoint_sha256
Get-FileHash -LiteralPath (Join-Path $run $item.checkpoint) -Algorithm SHA256
Get-Content -LiteralPath "$run/$name/selection.json" -Raw -Encoding utf8 | ConvertFrom-Json | Select-Object -ExpandProperty metrics
```

Đổi `$name` thành `ssdlite`, `yolo11s` hoặc `yolo26n` để xem mô hình tương ứng. Với nhánh phát triển, tra [con trỏ E0](../outputs/experiments/policenta_v31_01/E0_yolo11n_42.json) hoặc tệp cùng mẫu `<nhánh>_<mô hình>_<seed>.json` trong sổ. Không lấy thư mục mới nhất làm kết quả mặc định.

| Cần kiểm tra | Hồ sơ |
|---|---|
| Phần cứng, thư viện và điều kiện ban đầu | [Môi trường](../outputs/experiments/policenta_v31_01/environment.json), [đầu vào](../outputs/experiments/policenta_v31_01/preflight.json), [bộ nạp](../outputs/experiments/policenta_v31_01/loaders.json), [hồi quy bộ chấm](../outputs/experiments/policenta_v31_01/regression.json) |
| Tái lập mốc, ghép các thay đổi, chọn ứng viên | [E0](../outputs/experiments/policenta_v31_01/control.json), [E7](../outputs/experiments/policenta_v31_01/combination.json), [sàng lọc](../outputs/experiments/policenta_v31_01/screen.json) |
| So sánh từng seed và chuyển cấu hình sang bốn mô hình | [Quyết định](../outputs/experiments/policenta_v31_01/choice.json), [đối chiếu đầu vào](../outputs/experiments/policenta_v31_01/transfer.json) |
| Từng lượt | `configuration.json`, `complete.json`, `validation_results.json` tại thư mục lượt. Trong thư mục mô hình có `selection.json`, `optimizer.jsonl`, `policy/epoch-*.json`, `train_evaluation.json` và `validation_predictions.json` |
| Chấm và đo thời gian | [Khóa kết quả](../outputs/experiments/policenta_v31_01/results_lock.json), [khóa độ trễ](../outputs/experiments/policenta_v31_01/timing_lock.json), `scored_<mô hình>.json` và `timed_<mô hình>.json` |
| Bản xuất | [Mã băm bản xuất](../outputs/experiments/policenta_v31_01/v31_export.json), [nguồn và tệp](../deliverables/v31/metadata.json), [dữ liệu tổng hợp](../deliverables/v31/study.json) |

## 4. Quy trình đã thực hiện và cách tiếp tục khi gián đoạn

Phần này ghi lại lịch sử của sổ hiện tại. **Không chạy tuần tự các lệnh dưới đây trên bản đã hoàn tất.** Các lệnh tạo kết quả dựa vào hồ sơ đầu vào có sẵn và không tự tạo một nghiên cứu mới.

1. Kiểm kê tệp cần bảo toàn, xác minh dữ liệu, đối chiếu bộ nạp và chạy kiểm thử ban đầu. Bộ chấm mới tái lập đúng điểm validation của bốn mô hình V3. Chạy thử ngắn từng mô hình để xác nhận đường truyền dữ liệu, cập nhật gradient và nạp lại checkpoint.
2. Khóa kế hoạch. Chạy E0 và các thay đổi riêng trên YOLO11n seed 42. Hai thay đổi E2a và E5 đạt điều kiện ghép thành E7. So sánh E0 với E2a trên ba seed 42, 43, 44. Đưa cả E0 và E2a sang ba mô hình còn lại ở seed 42.
3. Khóa bốn checkpoint E2a, ngưỡng và danh sách ảnh trước khi mở test. Đăng ký một lần cho từng mô hình, sau đó đo độ trễ trên validation và xuất báo cáo từ kết quả đã ghi.

```powershell
# Nhật ký lệnh đã dùng. Các dòng được chú thích để tránh chạy nhầm.
# & $py -B -X utf8 -u -m src.psmart.v31.development regression
# foreach ($model in 'ssdlite','yolo11n','yolo11s','yolo26n') {
#     & $py -B -X utf8 -u -m src.psmart.v31.development smoke $model 42
# }
# & $py -B -X utf8 -u -m src.psmart.v31 plan
# & $py -B -X utf8 -u -m src.psmart.v31 develop
# & $py -B -X utf8 -u -m src.psmart.v31.final seal
# & $py -B -X utf8 -u -m src.psmart.v31.final test
# & $py -B -X utf8 -u -m src.psmart.v31.final timing
# & $py -B -X utf8 -u -m src.psmart.v31.publication
```

**Khi còn ở giai đoạn phát triển và chưa khóa test**, kiểm tra `status`, xác minh hồ sơ, bảo đảm không có tiến trình huấn luyện khác rồi mới chạy `& $py -B -X utf8 -u -m src.psmart.v31 develop`. Chương trình xác minh và dùng lại lượt có con trỏ hợp lệ. Lượt dở được chạy từ trọng số khởi tạo trong thư mục mới. Không nối thủ công nhật ký hoặc đè lên checkpoint dở.

E4 từng dừng sau epoch 15. Checkpoint lưu EMA ở FP16, thiếu trọng số huấn luyện gốc và trạng thái bộ sinh số ngẫu nhiên. Lượt thay thế chạy lại từ đầu với seed 42. Nhật ký gradient, cách lấy mẫu và điểm của 15 epoch đầu khớp. Xem [biên bản dừng](../outputs/experiments/policenta_v31_01/pause_after_E3_E4_epoch15.json) và [đối chiếu E4](../outputs/experiments/policenta_v31_01/replayed_e4.json). Bản dở không tính vào 19 lượt.

**Sau khi khóa test**, chỉ dùng lệnh xác minh ở mục 2. Giữ nguyên các tệp `attempt_*`, `prediction_*` và `scored_*`. Nếu bị gián đoạn sau khi đăng ký, phải đối chiếu bản ghi lần mở với khóa và bằng chứng dự đoán. Thiếu bằng chứng thì ghi nhận phần chưa thể phục hồi. Không xóa dấu đăng ký để chạy lại test. Bản xuất mặc định ở `deliverables/v31` được bảo vệ khỏi ghi đè.

## 5. Đọc đúng các bảng

- [Từng thay đổi](../deliverables/v31/ablations.csv) và [ba seed](../deliverables/v31/seeds.csv) dành cho YOLO11n. E0 là mốc cải tiến huấn luyện. [So sánh bốn mô hình](../deliverables/v31/detectors.csv) dùng seed 42 và SSDLite320 làm mốc kiến trúc. Các bảng này ghi mAP theo tỷ lệ 0–1. Xem cột `split` trong [bảng chỉ số](../deliverables/v31/metrics.csv) để phân biệt validation, test và mốc lịch sử.
- [Quá trình học](../deliverables/v31/learning.csv), [kích thước](../deliverables/v31/sizes.csv) và [lỗi](../deliverables/v31/errors.csv) giúp xem đánh đổi. G1 hẹp có cạnh ngắn dưới 32 px sau khi quy cạnh dài ảnh về 640 px. Mốc tối đa 184 báo nhầm G1 trên 179 ảnh validation là phép so sánh phụ. Ngưỡng chính tối đa F1 micro tại IoU 0,50 trên validation.
- [Độ trễ](../deliverables/v31/timing.csv) dùng 40 ảnh validation cùng thứ tự, batch 1, FP32, đồng bộ CUDA, chạy nóng năm ảnh đầu hai lượt. Phân biệt thời gian mô hình và thời gian từ đọc ảnh JPEG đến trả khung trên CPU. Không coi hai số này là thời gian toàn bộ thao tác trên trình duyệt.
- Dữ liệu chỉ gồm các Void có sẵn của Policenta v15. Trong 1.045 ảnh có 54 ảnh liên quan test được cách ly. Số ảnh thực sự học hoặc chấm là 612/682 train, 179/197 validation và 106/112 test. Test đã dùng trong V2/V3 nên chỉ hỗ trợ đối chiếu lịch sử. Chưa có ảnh âm toàn cảnh được xác nhận để suy ra tỷ lệ báo nhầm trên kệ hoàn toàn không có mục tiêu.

## 6. Kiểm tra đầu vào và web sau khi bàn giao

[Bộ kiểm thử ban đầu](../outputs/experiments/policenta_v31_01/initial_suite.log) đạt 97 ca. [Bộ kiểm thử cuối](../outputs/experiments/policenta_v31_01/full_suite_1797181121345665800.log) đạt 132 ca, không bỏ qua. Các lệnh xác minh ở mục 2 đọc hồ sơ đã khóa. Ba chương trình kiểm tra ở bước chuẩn bị được lưu để tra cứu. Không chạy lại hai chương trình đầu trên sổ đã hoàn tất vì chúng ghi tệp đầu vào.

- [Kiểm tra ảnh, nhóm và khóa](../outputs/experiments/policenta_v31_01/check_inputs.py) đối chiếu 864 G1 hẹp và 145 G2 hẹp ở train, 216 G1 hẹp ở validation.
- [So sánh hai bộ nạp](../outputs/experiments/policenta_v31_01/check_loaders.py) ghi [kết quả](../outputs/experiments/policenta_v31_01/loaders.json) với chênh RGB bằng 0 ở hai phép thử train A và D. Sai số tọa độ và vùng bỏ qua tối đa dưới 0,000062 px. Trường `empty_predictions` trong tệp là mốc lỗi bộ chấm cũ. [Kiểm thử V3.1](../tests/test_v31_metrics.py) yêu cầu Precision chưa xác định khi không có dự đoán hợp lệ và phân biệt lọc dưới ngưỡng với bỏ qua vùng.
- [Kiểm tra biến đổi trong bộ nhớ](../outputs/experiments/policenta_v31_01/check_geometry.py) có [bảng kiểm tra](../outputs/experiments/policenta_v31_01/check_geometry_tnm9pnrk/results.json) riêng trước khi cập nhật trọng số. Xem ảnh đối chiếu E3 cho [sát mép](../outputs/experiments/policenta_v31_01/check_geometry_tnm9pnrk/E3/policy/edge.png), [G1 hẹp](../outputs/experiments/policenta_v31_01/check_geometry_tnm9pnrk/E3/policy/G1_narrow.png), [G2](../outputs/experiments/policenta_v31_01/check_geometry_tnm9pnrk/E3/policy/G2.png), [G3](../outputs/experiments/policenta_v31_01/check_geometry_tnm9pnrk/E3/policy/G3.png) và [vùng bỏ qua](../outputs/experiments/policenta_v31_01/check_geometry_tnm9pnrk/E3/policy/mixed.png). Các ảnh này chỉ minh họa phép biến đổi.

Khi máy chủ hai phiên bản đang chạy ở cổng 8765, có thể kiểm tra trên Chrome như dưới đây. Cần Node.js và Chrome tại đường dẫn Windows trong hai chương trình. Các lượt kiểm tra sử dụng ảnh validation công khai, ghi ảnh chụp vào thư mục mới. Lệnh đầu kiểm tra bố cục dùng chung, lệnh sau kiểm tra phiên bản, tải ảnh, kết quả từng mô hình và đối chứng.

```powershell
$env:TEMP = (Resolve-Path '.cache/tmp').Path
$env:TMP = $env:TEMP
node scripts/web-v3-browser.mjs 8765 layout
node scripts/web-v31-check.mjs 8765
```

[Bố cục 8 kích thước](../outputs/web_demo/policenta_v3/20261213165209121-layout/layout.json) · [Kiểm tra đối chứng](../outputs/web_demo/policenta_v31/20261213165855006-study/audit.json) · [API V2 và V3 độc lập](../outputs/experiments/policenta_v31_01/legacy_api_1797180904999525100.json) · [Phân tích và giới hạn](POLICENTA_V31_RESULTS.md)
