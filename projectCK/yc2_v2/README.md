# YC2 V2 - collector mot nhom Facebook

YC2 V2 duoc xay lai tu cach tiep can GraphQL trong `projectCK/reference/code.zip`.
Du an chi xu ly **mot nhom**, mot Chromium va mot trang tai mot thoi diem. Chi su
dung voi nhom va tai khoan duoc phep truy cap; khong dung de vuot checkpoint,
CAPTCHA, gioi han dich vu hoac dieu khoan cua Facebook.

## Nguyen tac

- SQLite la nguon du lieu chuan; JSONL chi la ban xuat.
- Bai va cursor cua mot trang duoc commit trong cung giao dich.
- Mot `post_id` chi xuat hien mot lan.
- Gap dang nhap, checkpoint, HTTP 401/403/429/503 hoac ma gioi han thi dung.
- Khong tu khoi dong lai vo han, khong chay nhieu worker.
- `cookies.json`, `config.toml` va `.runs/` khong duoc commit.

## Cai dat tren Windows

```powershell
Set-Location D:\Study\NLP\projectCK\yc2_v2
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -e .
& .\.venv\Scripts\python.exe -m playwright install chromium
Copy-Item config.example.toml config.toml
```

Dat Cookie-Editor JSON hop le tai `cookies.json`. Tep phai co cookie `c_user` va
`xs`; chuong trinh khong in gia tri cookie ra log.

## Lenh

```powershell
& .\.venv\Scripts\python.exe -m yc2_v2 doctor
& .\.venv\Scripts\python.exe -m yc2_v2 plan
& .\.venv\Scripts\python.exe -m yc2_v2 run --limit 10 --show
& .\.venv\Scripts\python.exe -m yc2_v2 resume --show
& .\.venv\Scripts\python.exe -m yc2_v2 status
& .\.venv\Scripts\python.exe -m yc2_v2 validate
& .\.venv\Scripts\python.exe -m yc2_v2 export
```

`run` tao mot muc tieu co dinh va luu vao SQLite. `resume` giu nguyen muc tieu
do. Ctrl+C dung an toan; trang dang xu ly se duoc doc lai neu cursor chua commit.

## Tieu chi bai sach

- URL, group ID va post ID phai nhat quan.
- Caption co it nhat bon chu Han-Nom va khong trung nam mau loai tru cua giang vien.
- Co tac gia va ngay `YYYY/MM/DD` theo UTC+7.
- Attachment cua chinh bai co anh JPG/PNG tren CDN Facebook, rong hon 400 px.
- Khong lay anh tu comment, avatar, video preview hoac shared story long ben trong.

Ban xuat tai `.runs/exports/<timestamp>/` gom `clean.jsonl` va `report.json`.
Moi dong `clean.jsonl` co dung nam truong: `post_id`, `url`, `caption`, `date`,
`author`.

## Kiem thu ngoai tuyen

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Test trinh duyet chi chay khi dat `YC2_V2_BROWSER_TEST=1`; phan hoi trong test
duoc mo phong cuc bo va khong ket noi Facebook.
