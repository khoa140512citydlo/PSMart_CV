# Bộ dữ liệu Policenta đã chốt nhãn

**Phiên bản dùng cho Prompt 6A là `v002`.** Gói có đủ 930 ảnh Policenta được người dùng chốt theo lô, gồm 684 train, 203 validation và 43 ảnh giữ riêng do có liên hệ đã biết hoặc nghi cùng cảnh với test. Gói kế thừa 20 ảnh test của `public_v0`. [Dataset card v002](v002/dataset_card.md) · [Danh mục 930 ảnh](v002/collection.csv) · [Cấu hình huấn luyện](v002/data.yaml)

Cột `label_origin` ghi nguồn nhãn theo ảnh. `v002` có 266 ảnh dùng nhãn đã duyệt từng ảnh, 369 dùng nhãn làm việc, 8 đề xuất âm tính được chốt qua xác nhận theo lô và 287 dùng nhãn `Void` từ bản xuất Policenta. [Xác nhận phạm vi](../../manifests/policenta_approved.bulk_signoff_930.json) · [Dataset card v001](v001/dataset_card.md)

Lượt chốt thêm hoặc cập nhật nhãn Policenta tạo một phiên bản trong cùng thư mục này. Công cụ kế thừa phạm vi 930 ảnh, dùng nhãn mới đã duyệt khi có và khóa bản mới. Dùng cùng phiên bản khóa cho cả ba mô hình. Ví dụ lệnh kiểm chứng `v002` và đóng gói `v003` khi có bản nhãn làm việc `train_val_annotations_004`.

```powershell
& '.\scripts\project-python.ps1' -B -m src.psmart.build_policenta_approved --version v002 --verify
& '.\scripts\project-python.ps1' -B -m src.psmart.build_policenta_approved `
  --version v003 `
  --annotations 'data/working/label_review/relabel_001/policenta_review/train_val_annotations_004'
```
