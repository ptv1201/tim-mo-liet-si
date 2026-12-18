# Quyển đồ án tốt nghiệp (LaTeX, template SOICT)

## Biên dịch trên Overleaf

1. Overleaf → **New Project → Upload Project** → chọn `bao_cao/do_an_latex_overleaf.zip`.
2. **Menu → Compiler: pdfLaTeX**, **Main document: `DoAn.tex`**.
3. Bấm **Recompile**. Lần đầu có thể phải bấm 2–3 lần để mục lục, danh mục hình/bảng, tài liệu tham khảo và danh mục từ viết tắt cập nhật đủ.

## Cấu trúc

| Tệp | Nội dung |
|---|---|
| `DoAn.tex` | Tệp chính (giữ nguyên định dạng template, bổ sung gói vẽ hình, bảng) |
| `Bia.tex`, `Bia_lot.tex` | Bìa, bìa lót |
| `Tu_viet_tat.tex` | Danh mục thuật ngữ và từ viết tắt |
| `Chuong/0_*.tex` | Lời cảm ơn, tóm tắt, abstract |
| `Chuong/1_…6_*.tex` | Sáu chương nội dung |
| `Chuong/Phu_luc_A.tex` | Phụ lục: bảng tóm tắt 46 luật |
| `Danh_sach_tai_lieu_tham_khao.bib` | Tài liệu tham khảo (IEEE) |
| `Hinhve/` | Ảnh chụp màn hình ứng dụng |
| `sinh_tu_dong/` | Bảng sinh tự động từ mã nguồn (không sửa tay) |
| `cong_cu/sinh_phu_luc.py` | Công cụ sinh lại các bảng trong `sinh_tu_dong/` |

## Việc sinh viên cần tự làm trước khi nộp

- [ ] Điền email, chương trình đào tạo, tên khoa, giảng viên hướng dẫn ở `Bia.tex` và `Bia_lot.tex` (tìm `TODO`).
- [ ] Viết lại **Lời cảm ơn** bằng lời của mình (`Chuong/0_2_Loi_cam_on.tex`).
- [ ] Đối chiếu các chỗ có nhãn đỏ **[cần đối chiếu]** (số liệu liệt sĩ toàn quốc, số hiệu và ngày hiệu lực văn bản pháp luật, thời gian tồn tại các tỉnh hợp nhất). Kiểm tra xong thì trong `DoAn.tex` đổi dòng `\newcommand{\doichieu}{…}` thành `\newcommand{\doichieu}{}` để ẩn nhãn.
- [ ] Đọc lại toàn bộ, sửa văn phong cho đúng giọng của mình; hỏi giảng viên về quy định của Trường đối với việc dùng công cụ AI hỗ trợ viết và ghi nhận nếu cần.

## Sinh lại các bảng tự động (khi luật hoặc kết quả đánh giá thay đổi)

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py evaluate_matching --sample 300 --decisions --out ..\bao_cao\ket_qua_danh_gia_v9.json
$env:DANH_GIA_JSON="..\bao_cao\ket_qua_danh_gia_v9.json"
.\.venv\Scripts\python.exe manage.py shell -c "__file__='../bao_cao/do_an_latex/cong_cu/sinh_phu_luc.py'; exec(open(__file__, encoding='utf-8').read())"
```
