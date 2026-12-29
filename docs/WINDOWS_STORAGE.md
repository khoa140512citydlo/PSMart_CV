# Làm việc trên Windows: đặt tài nguyên dự án trên ổ D

## 1. Mục tiêu và phạm vi

Tài liệu này dùng khi bạn tạo folder dự án trong VS Code trên máy Windows. Đường dẫn minh họa là **`D:\PSMart_CV`**; bạn có thể đổi tên folder trước khi bắt đầu.

Môi trường dataset tại `D:\PSMart_CV` đã được kiểm tra ngày 04/12/2026. Prompt 4 bổ sung môi trường huấn luyện GPU vào cùng `.venv` ngày 05/12/2026.

Windows, driver NVIDIA, VS Code, Codex và bản Python nền có thể vẫn có dữ liệu riêng trên C. Một Python nền ở C vẫn tạo được môi trường `.venv` trên D; các packages của dự án phải được cài vào `.venv` đó. Vì vậy, mục tiêu kiểm chứng là **tài nguyên do dự án quản lý nằm dưới folder dự án**, không phải toàn máy ngừng ghi dữ liệu lên C.

## 2. Những vị trí cần quản lý

| Thành phần | Đường dẫn tính từ folder dự án |
|---|---|
| Python environment và thư viện | `.venv\` |
| Cache tải packages của pip | `.cache\pip\` |
| Cache Torch Hub và trọng số torchvision | `.cache\torch\` |
| Cache Hugging Face | `.cache\huggingface\` |
| File tạm của tiến trình dự án | `.cache\tmp\` |
| Config Ultralytics | Bên dưới `.config\` |
| Config/cache Matplotlib | `.config\matplotlib\` |
| Trọng số tiền huấn luyện chủ động tải | `models\pretrained\` |
| Trọng số chọn để triển khai | `models\trained\` |
| Dữ liệu tải về, chưa chỉnh sửa | `data\raw\` |
| Dữ liệu chuẩn hóa theo phiên bản | `data\processed\` |
| Kết quả train, evaluate, predict | `outputs\` |
| Ảnh nhân viên tải lên và SQLite | `runtime\` |

`.venv`, cache, token và các file lớn không đưa vào Git. Giữ mã nguồn, cấu hình, manifest dữ liệu và hướng dẫn tái lập trong Git. Không di chuyển `.venv` từ dự án cũ sang: môi trường ảo nên được tạo mới ở đúng vị trí và tái tạo từ danh sách phụ thuộc.

## 3. Kiểm tra máy trước khi cài thư viện

Trong VS Code, mở **Terminal → New Terminal**, chọn PowerShell và kiểm tra:

```powershell
Get-PSDrive D
py -3.11 --version
nvidia-smi
```

Nếu không tìm thấy Python 3.11 hoặc `nvidia-smi`, dừng phần cài GPU và gửi kết quả cho Codex kiểm tra. Không tự cài lại CUDA hoặc driver chỉ vì một lệnh thất bại.

Kế hoạch ưu tiên Python 3.11 để bắt đầu; phiên bản và GPU thực tế vẫn phải được kiểm tra trên máy đang làm dự án. Việc tải và rà soát dataset không phải chờ cài xong môi trường GPU.

## 4. Tạo lại `.venv` trong dự án

Ở gốc workspace, dùng launcher cho mỗi lần chạy. Launcher xác định gốc dự án từ vị trí script, kiểm tra ổ D, tạo thư mục cache/cấu hình/tạm, rồi gọi Python với các biến đó trong tiến trình con. Khi lệnh kết thúc, shell lấy lại các giá trị môi trường trước đó.

Chỉ khi chưa có `.venv`, dùng Python nền đã kiểm tra. Đường dẫn bên dưới là Python nền thực tế trên máy ngày 04/12/2026.

```powershell
& '.\scripts\project-python.ps1' --create-venv 'D:\Android\DevData\Python\Python311\python.exe'
& '.\scripts\project-python.ps1' -m src.psmart.check_environment --before-install
```

Launcher từ chối ghi đè `.venv` hiện có. Bước kiểm tra trước khi cài xác nhận Python, site-packages, pip, pip cache và quyền ghi file tạm đều thuộc workspace.

## 5. Cài và kiểm tra công cụ dataset

Cài lại đúng các phiên bản đã kiểm tra trên Python 3.11 x64, bằng wheel từ PyPI:

```powershell
& '.\scripts\project-python.ps1' -m pip install --index-url 'https://pypi.org/simple' --only-binary=:all: -r requirements-dataset.txt
& '.\scripts\project-python.ps1' -m src.psmart.check_environment
```

Lần thiết lập đầu đã chạy lệnh sau để chọn các wheel tương thích và lưu báo cáo cài đặt. File `requirements-dataset.txt` ghim các phiên bản lấy từ lần này.

```powershell
& '.\scripts\project-python.ps1' -m pip install --index-url 'https://pypi.org/simple' --only-binary=:all: --report 'outputs/environment/dataset-install.json' Pillow PyYAML ImageHash
```

Pillow, PyYAML và ImageHash đọc dữ liệu cục bộ trong công cụ audit. Kiểm tra đã thực hiện gồm lưu và mở lại ảnh PNG tạm, tính pHash bằng ImageHash và phân tích YAML. Giai đoạn này chỉ cài nhóm dataset. Khi bổ sung thư viện có cơ chế tải riêng, kiểm tra lại đường dẫn thực tế theo phiên bản được cài.

## 6. Chọn đúng Python trong VS Code

1. **File → Open Folder** và mở `D:\PSMart_CV`.
2. `Ctrl+Shift+P` → **Python: Select Interpreter**.
3. Chọn `D:\PSMart_CV\.venv\Scripts\python.exe`.
4. Nếu chạy notebook, chọn riêng **kernel `.venv`** của dự án.

Codex có thể thêm cấu hình workspace:

```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}\\.venv\\Scripts\\python.exe"
}
```

Setting này là mặc định ban đầu. Nếu workspace đã chọn interpreter khác, sửa setting không tự chuyển lựa chọn cũ; vẫn phải dùng **Select Interpreter**.

Không cần activate môi trường. Dùng launcher để mỗi lệnh đều có cấu hình cache và file tạm của dự án:

```powershell
& '.\scripts\project-python.ps1' -m pip check
```

## 7. Terminal mới và Codex phải nạp lại cấu hình

Biến đặt bằng `$env:...` hoặc phạm vi `Process` chỉ tồn tại trong terminal hiện tại và tiến trình con. Mở terminal mới, khởi động lại VS Code hoặc để Codex chạy shell khác không bảo đảm các biến vẫn còn.

Vì vậy, yêu cầu Codex xây hai lớp khởi động:

- **Khởi động từng lệnh:** nạp project root và biến cache trước khi cài thư viện, chạy audit, train, evaluate hoặc backend; luôn gọi đúng Python trong `.venv`.
- **Khởi động trong Python:** module dùng chung thiết lập và kiểm tra các đường dẫn trước khi import Ultralytics, Hugging Face, Matplotlib hoặc thư viện có cache riêng. Nếu đường dẫn ra ngoài project root, báo lỗi rõ ràng.

Không chỉ tạo một file `.env` rồi cho rằng mọi công cụ tự đọc nó. Python, terminal, notebook và Codex cần được kết nối rõ ràng với bước khởi tạo. Với notebook đã import thư viện trước khi đặt biến, restart kernel và chạy lại phần khởi tạo đầu tiên.

Bạn có thể giao Codex yêu cầu sau:

> Trong workspace hiện tại trên D, thiết kế bootstrap môi trường cho từng lệnh và một module Python dùng chung trước mọi import thư viện có cache. Kiểm tra `.venv`, pip cache, Torch/HF/Ultralytics/Matplotlib và temp đều nằm dưới project root. Không thay biến toàn máy, HOME, CODEX_HOME hoặc PATH hệ thống. Không tự tạo lại hay ghi đè `.venv` đã tồn tại. Trước mắt chỉ chuẩn bị công cụ dataset; chưa tải trọng số, chưa cài GPU packages và chưa bắt đầu train.

## 8. Khi chuyển sang huấn luyện

Codex kiểm tra Python, NVIDIA driver và GPU thực tế, rồi chọn cặp `torch`/`torchvision` tương thích theo trang cài đặt chính thức PyTorch. Số CUDA hiển thị trong `nvidia-smi` chưa chứng minh `.venv` đang dùng PyTorch hỗ trợ GPU; không chọn wheel chỉ dựa vào con số đó.

Prompt 4 dùng PyTorch `2.9.1+cu128`, Torchvision `0.24.1+cu128` và Ultralytics `8.4.40`. Sau khi cài công cụ dataset theo mục 5, cài cặp CUDA từ kho PyTorch trước rồi dùng PyPI cho nhóm thư viện huấn luyện còn lại. Chạy các lệnh sau từ PowerShell trong workspace.

```powershell
& '.\scripts\project-python.ps1' -m src.psmart.check_environment --before-install
if ($LASTEXITCODE -ne 0) { throw 'Project environment check failed.' }
& '.\scripts\project-python.ps1' -m pip install --only-binary=:all: --index-url 'https://download.pytorch.org/whl/cu128' -c requirements-training.txt 'torch==2.9.1+cu128' 'torchvision==0.24.1+cu128'
if ($LASTEXITCODE -ne 0) { throw 'CUDA wheel installation failed.' }
& '.\scripts\project-python.ps1' -m pip install --only-binary=:all: --index-url 'https://pypi.org/simple' -r requirements-training.txt
if ($LASTEXITCODE -ne 0) { throw 'Training dependency installation failed.' }
& '.\scripts\project-python.ps1' -B -m src.psmart.smoke_train environment
```

Cả phép nhân ma trận và Torchvision NMS đều chạy thành công trên CUDA 12.8 với RTX 4060 Laptop, driver 616.87. `pip check` đạt. Xem [phiên bản đã ghim](../requirements-training.txt), [kiểm tra môi trường](../outputs/environment/prompt4-environment.json), [báo cáo wheel PyTorch](../outputs/environment/prompt4-pytorch-install.json) và [báo cáo wheel Ultralytics](../outputs/environment/prompt4-ultralytics-install.json).

## 9. Trọng số YOLO và kết quả phải dùng đường dẫn rõ ràng

`TORCH_HOME` quản lý cache Torch Hub, không tự điều khiển mọi file YOLO. `weights_dir` của Ultralytics cũng không thay thế việc chỉ rõ đường dẫn: dùng tên trần như `YOLO("yolo11n.pt")` có thể tải file vào thư mục đang chạy.

Sau khi môi trường huấn luyện sẵn sàng, mã nguồn cần theo nguyên tắc:

```python
import os
from pathlib import Path

# Bootstrap của dự án phải chạy trước import Ultralytics.
root = Path(os.environ["SHELF_PROJECT_ROOT"]).resolve()
from ultralytics import YOLO, settings

settings.update({
    "datasets_dir": str(root / "data"),
    "weights_dir": str(root / "models" / "pretrained"),
    "runs_dir": str(root / "outputs"),
})

model = YOLO(str(root / "models" / "pretrained" / "yolo11n.pt"))
```

Đoạn minh họa có thể kích hoạt tải trọng số nếu tệp chưa có. Runner của Prompt 4 kiểm tra tệp cùng SHA-256 trước khi nạp, tắt mạng và tự cài đặt trong Ultralytics, rồi cấp thư mục riêng cho từng lượt chạy dưới `outputs/train`. Xem [nguồn checkpoint và SHA-256](../models/pretrained/checkpoints.json). SQLite và ảnh tải lên thuộc `runtime`.

Ultralytics có thể thêm thư mục con `Ultralytics` vào `YOLO_CONFIG_DIR` tùy phiên bản. Kiểm tra nơi lưu thực tế thay vì mặc định một tên file settings cố định. Hugging Face có thể lưu token trong `HF_HOME`; không commit `.cache`.

Nếu sau này chọn uv, bổ sung `UV_CACHE_DIR` dưới `.cache\uv` và `UV_PYTHON_INSTALL_DIR` dưới `.tools\python`. Nếu thêm Node, cấu hình npm cache và `node_modules` trong dự án.

## 10. Điều kiện hoàn thành bước môi trường

- Folder dự án và `.venv` ở D; không đụng môi trường các lab cũ.
- VS Code và notebook chọn đúng interpreter/kernel.
- Cache và temp của tiến trình dự án được kiểm tra bằng đường dẫn thực tế.
- Công cụ dataset import được và `pip check` không báo xung đột.
- Terminal/Codex chạy lệnh mới đều nạp bootstrap trước.
- Trước khi train, PyTorch thực hiện được phép tính CUDA; phiên bản được ghi lại.
- Trọng số, ảnh, database và output có đường dẫn cụ thể dưới project root.

## Kiểm tra thực tế ngày 04/12/2026

| Mục | Kết quả |
|---|---|
| Workspace | `D:\PSMart_CV` |
| Ổ D | Còn 432,41 GiB trước khi cài |
| Python mới | `D:\PSMart_CV\.venv\Scripts\python.exe` (3.11.9 x64) |
| Site-packages | `D:\PSMart_CV\.venv\Lib\site-packages` |
| pip cache | `D:\PSMart_CV\.cache\pip` (do `pip cache dir` xác nhận) |
| Temp | `D:\PSMart_CV\.cache\tmp` (đã tạo và ghi tệp thử) |
| Thư mục nhận Policenta v15 | `D:\PSMart_CV\data\raw\public\policenta_v15` |
| NVIDIA | GeForce RTX 4060 Laptop GPU, 8188 MiB, driver 610.60, kiểm tra bằng `nvidia-smi` |

Launcher chạy thành công từ tiến trình PowerShell mới với thư mục làm việc `docs`. Bootstrap cũng được chạy trực tiếp bằng interpreter dự án ở một tiến trình riêng. `pip check` không báo xung đột. Nhật ký ở `outputs/environment/dataset-check.txt`, báo cáo cài wheel ở `outputs/environment/dataset-install.json`, các phiên bản ở [requirements-dataset.txt](../requirements-dataset.txt).

Đã xác nhận biến của Torch, Hugging Face, Ultralytics và Matplotlib trỏ vào `.cache` hoặc `.config` dưới workspace. Chưa cài các thư viện đó hoặc đo CUDA. Cấu hình terminal và debugger của VS Code đã được ghi vào `.vscode`; chưa bấm chạy debugger trong giao diện VS Code.

Lượt đối chiếu bàn giao kiểm tra lại quyền tạo, đọc và xóa tệp; đường dẫn trong bảng tiếp tục đúng. `pip check` và thử đọc ảnh/YAML bằng môi trường dataset đều đạt. Máy ghi nhận driver NVIDIA **616.87**, GPU vẫn là RTX 4060 Laptop 8188 MiB. Xem [nhật ký đối chiếu môi trường](../outputs/environment/handoff-check-20261204T235741-8f02e3.txt). Chỉ kiểm tra GPU bằng `nvidia-smi` ở lượt này.

## Nguồn chính thức

- Python venv: https://docs.python.org/3/library/venv.html
- pip cache và yêu cầu virtual environment: https://pip.pypa.io/en/stable/cli/pip/
- Torch Hub và `TORCH_HOME`: https://docs.pytorch.org/docs/stable/hub.html
- Cài PyTorch theo môi trường: https://pytorch.org/get-started/locally/
- Hugging Face environment variables: https://huggingface.co/docs/huggingface_hub/main/en/package_reference/environment_variables
- Hugging Face datasets cache: https://huggingface.co/docs/datasets/en/cache
- Ultralytics settings: https://docs.ultralytics.com/usage/settings
- Ultralytics config directory: https://docs.ultralytics.com/reference/utils/__init__/
- VS Code Python environments: https://code.visualstudio.com/docs/python/environments
- VS Code Python settings: https://code.visualstudio.com/docs/python/settings-reference
- uv cache, khi cần: https://docs.astral.sh/uv/concepts/cache/
- uv storage, khi cần: https://docs.astral.sh/uv/reference/storage/
