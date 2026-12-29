# Thực hiện và kiểm chứng Policenta V3

Mở PowerShell từ thư mục gốc dự án trên ổ D. Dùng môi trường .venv qua launcher của dự án. Để xem kết quả có sẵn, dùng [hồ sơ thực nghiệm](POLICENTA_V3_RESULTS.md) hoặc lệnh mở web ở cuối trang. Không cần huấn luyện lại để xem dự án.

## 1. Kiểm tra đầu vào và quyết định

[Bằng chứng môi trường và test đầu vào](../outputs/audits/policenta_v3_start_20261213_01) · [Quy tắc và kiểm tra dữ liệu](POLICENTA_V3_DATA.md)

```powershell
$py = '.\scripts\project-python.ps1'
$v3 = 'policenta_void_3class_v3'
nvidia-smi
Get-PSDrive D
Get-ChildItem models/pretrained -File | Get-FileHash -Algorithm SHA256
& $py -B -X utf8 -m src.psmart.build_policenta_void_g1_g5 --verify --version v2
& $py -B -X utf8 -m src.psmart.audit_v3 progress
& $py -B -X utf8 -m src.psmart.audit_v3 disagree
& $py -B -X utf8 -m src.psmart.build_policenta_v3 --verify
Get-FileHash "data/processed/$v3/lock.json"
& $py -B -X utf8 -c "import runpy;runpy.run_path('outputs/audits/policenta_v3_start_20261213_01/verify_v2_evidence.py')"
```

### Hồ sơ tạo mới đã thực hiện

Chỉ chạy khi tạo hồ sơ từ đầu ở một workspace chưa có các thư mục đích. Phiên bản hiện có đã khóa. Các tệp quyết định trực quan được giữ trong [thư mục rà](../data/working/label_review/policenta_v3/). Chương trình không thể tái tạo lượt xem ảnh chỉ từ mã lớp cũ. Thời điểm từng lô lấy từ thời điểm ghi tệp trên máy gốc. Dùng chính sổ đã khóa để truy xuất lịch sử sau sao chép.

```powershell
& $py -B -X utf8 -m src.psmart.void_v3_sheets --examples
& $py -B -X utf8 -m src.psmart.void_v3_sheets
# Cố định rules.md, xem các bảng và ghi blind_* theo dòng nguồn.
& $py -B -X utf8 -m src.psmart.audit_v3 pairs
# Xem ảnh nghi vấn và ghi pairs/review.json.
& $py -B -X utf8 -m src.psmart.audit_v3 sample
# Rà lặp, lưu repeat/batch.json, đối chiếu rồi ghi adjudication.json.
& $py -B -X utf8 -m src.psmart.build_policenta_v3 --build
```

## 2. Kiểm thử và chạy kỹ thuật

```powershell
& $py -B -X utf8 -m unittest discover -s tests
Get-ChildItem templates/web_demo/static -Filter *.js | ForEach-Object { node --check $_.FullName }
& $py -B -X utf8 -m src.psmart.run_detector_comparison --dataset $v3 --help
& $py -B -X utf8 -m src.psmart.run_detector_comparison --dataset $v3 trial --help
& $py -B -X utf8 -m src.psmart.run_detector_comparison --dataset $v3 preflight --model all
```

Hai lệnh sau dùng GPU, mỗi lệnh tạo thư mục mới. Lượt ngắn lấy 12 ảnh mỗi tập và phủ cả ba lớp, ảnh có mặt nạ cùng ảnh bỏ qua toàn bộ. Lượt pilot đi qua 612 ảnh train và 197 ảnh validation, trong đó 179 ảnh đóng góp vào điểm.

```powershell
& $py -B -X utf8 -m src.psmart.run_detector_comparison --dataset $v3 smoke --model all --batch 4 --seed 42
& $py -B -X utf8 -m src.psmart.run_detector_comparison --dataset $v3 pilot --model all --batch 4 --seed 42 --patience 15
```

[Smoke thực tế](../outputs/train/v3_A_all_policenta_void_3class_v3_smoke_20261212T215724Z_vltaalm0/validation_results.json) · [Pilot thực tế](../outputs/train/v3_A_all_policenta_void_3class_v3_pilot_20261212T215812Z_2oix7h47/validation_results.json). Mỗi mô hình có orientation.jpg với khung chuẩn xanh lá, dự đoán cam, vùng bỏ qua xám. Điểm hai lượt này chỉ dùng kiểm tra kỹ thuật.

## 3. Đối chứng và huấn luyện chính

[Sổ chạy tuần tự](../outputs/experiments/policenta_v3_01/plan.json) khóa cấu hình, ảnh và bằng chứng pilot trước A. Lệnh budget dưới đây trỏ đúng các lượt đã dùng. Để tiếp tục sau gián đoạn giữa hai mô hình, gọi lại giai đoạn đang dang dở. Hệ thống kiểm tra hash, chỉ tái sử dụng lượt đã hoàn thành và đăng ký. Lượt dở được giữ, lần chạy thay thế tạo thư mục mới từ trọng số ban đầu. Không ghép log dở hoặc chọn seed sau khi xem kết quả.

```powershell
$driver = 'src.psmart.v3_protocol'
& $py -B -X utf8 -u -m $driver --dataset $v3 budget --smoke 'outputs/train/v3_A_all_policenta_void_3class_v3_smoke_20261212T215724Z_vltaalm0' --pilot 'outputs/train/v3_A_all_policenta_void_3class_v3_pilot_20261212T215812Z_2oix7h47'
& $py -B -X utf8 -u -m $driver --dataset $v3 trials
& $py -B -X utf8 -u -m $driver --dataset $v3 resolution
& $py -B -X utf8 -u -m $driver --dataset $v3 train
```

Chỉ chạy một việc nặng tại một thời điểm. Bốn lượt A–D dùng YOLO11n 640, seed 42, batch 4, mỗi lượt 5 epoch, patience 0. Giữ 612 mẫu mỗi epoch. Lượt 960 dùng cấu hình đã chọn và cùng số epoch để kiểm tra riêng. Bốn lượt chính khởi tạo lại từ checkpoint pretrained với seed 42, tối đa 30 epoch, patience 15. Báo điểm nạp lại từ selection.json. Đường học dùng điểm ghi mỗi epoch, có thể lệch nhẹ do làm tròn và lưu checkpoint.

## 4. Khóa trước test, phân tích và xuất báo cáo

```powershell
& $py -B -X utf8 -m src.psmart.v3_size_analysis
& $py -B -X utf8 -u -m $driver --dataset $v3 seal
& $py -B -X utf8 -u -m $driver --dataset $v3 test
& $py -B -X utf8 -u -m $driver --dataset $v3 timing
& $py -B -X utf8 -u -m $driver --dataset $v3 analyze
& $py -B -X utf8 -u -m $driver --dataset $v3 publish
```

Chỉ chạy test sau khi seal thành công. Trước khi mở test, hệ thống tạo duy nhất một tệp `attempt_<mô hình>.json` trong sổ thực nghiệm, kể cả khi gọi CLI trực tiếp. Nếu tệp này có mặt nhưng thiếu kết quả hoàn chỉnh, giữ nguyên thư mục `test_attempt_*` và kiểm tra thủ công. Chỉ có thể phục hồi từ tệp dự đoán có đủ 112 ID đúng thứ tự và bằng chứng đúng checkpoint. Không tự chạy test lần hai. Mỗi mô hình có một tệp test/results.json và một báo cáo tốc độ. Lệnh publish tạo mới deliverables/v3 và từ chối ghi đè. Khi đã có bộ báo cáo, dùng kiểm tra API dưới đây.

## 5. Kiểm thử API và mở trình diễn

```powershell
& $py -B -X utf8 -m src.psmart.web_v3_check --device cpu
& $py -B -X utf8 -m src.psmart.web_demo --dataset $v3 --port 8765
```

Mở [web cục bộ](http://127.0.0.1:8765/). Để chạy V2 ở cổng khác, dùng lệnh độc lập với phiên bản ghi rõ.

```powershell
& '.\scripts\project-python.ps1' -B -X utf8 -m src.psmart.web_demo --dataset policenta_void_g1_g5_v2 --port 8767
```

Bộ kiểm thử trình duyệt sử dụng Chrome thật trên Windows và Node. Đặt cổng theo máy chủ V3 đang chạy. Bài resilience tạo tình huống thiếu mô hình, lỗi mạng và phản hồi chậm ngay trong trình duyệt kiểm thử, giữ nguyên checkpoint và máy chủ.

```powershell
$env:TEMP = (Resolve-Path '.cache/tmp').Path
$env:TMP = $env:TEMP
node scripts/web-v3-browser.mjs 8765 layout
node scripts/web-v3-browser.mjs 8765 flows
node scripts/web-v3-browser.mjs 8765 resilience
```
