# 和習 · JLPT N1 Web App

Web tĩnh cho GitHub Pages. Giao diện theo file UI gốc; dữ liệu thật 6 cuốn N1
(5.140 câu trắc nghiệm + 10.892 flashcard), đăng nhập chỉ bằng tên + mật khẩu,
tiến trình từng người dùng lưu trên Supabase + cache localStorage.

## Cấu trúc
- `index.html` — UI gốc (font/màu/bố cục giữ nguyên), dữ liệu mẫu đã thay bằng 6 cuốn thật
- `integration.js` — tải dữ liệu theo sách, đăng nhập, đồng bộ tiến trình, ôn câu sai, Anki thật
- `config.js` — Supabase URL + publishable key (đã điền)
- `data/*.json` — dữ liệu từng sách (tải lazy khi mở sách)
- `export_data.py`, `build_index.py` — script tạo lại dữ liệu/index
- `supabase_setup.sql` — tạo bảng progress + RLS

## Việc cần làm trên Supabase (1 lần)
1. Dashboard > SQL Editor: dán toàn bộ `supabase_setup.sql` và Run.
2. Authentication > Providers > Email: TẮT "Confirm email"
   (app dùng email giả `username@users.n1app.local`, không gửi mail xác thực được).
3. Authentication > URL Configuration: thêm Site URL là địa chỉ GitHub Pages của bạn.

## Deploy GitHub Pages
1. Upload toàn bộ thư mục này lên repo (branch `main`, thư mục gốc).
2. Repo > Settings > Pages > Source: Deploy from a branch > `main` / (root) > Save.
3. Mở `https://<username>.github.io/<repo>/`.

Lưu ý: repo public thì ai cũng xem được dữ liệu sách trong `data/*.json`.
Publishable key trong `config.js` an toàn để công khai vì RLS khóa dữ liệu theo từng user;
tuyệt đối không đưa `service_role` key lên web.
