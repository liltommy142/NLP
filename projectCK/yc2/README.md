# YC2 · Thu thập bài Facebook

Hướng dẫn PowerShell cho nhóm [322453387859386](https://www.facebook.com/groups/322453387859386/). Lượt thử lớn đặt mục tiêu **10.000 bài duy nhất** và lưu vào `posts.jsonl`.

## 1. Cập nhật mã từ GitHub

```powershell
Set-Location 'D:\Study\NLP'
git switch main
if ($LASTEXITCODE -ne 0) { throw 'Không chuyển được sang nhánh main.' }
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) { throw 'Git pull thất bại. Xem lỗi Git ở trên.' }

Set-Location '.\projectCK\yc2'
if (-not (Select-String -LiteralPath '.\run_yc2_trial.ps1' -SimpleMatch 'Target posts for this run:' -Quiet)) {
    git status --short -- .
    throw 'Script trên máy vẫn là bản cũ.'
}
```

## 2. Chuẩn bị Python và đăng nhập

Chạy từ thư mục `yc2`. Tạo môi trường Python 3.12 một lần. Khi đã có `.venv-yc2`, bỏ dòng tạo môi trường và chạy lại lệnh cài thư viện sau khi `requirements.txt` thay đổi. Lệnh cài Chromium dùng phiên bản trình duyệt tương ứng với Playwright đã ghim trong dự án.

```powershell
py -3.12 -m venv .venv-yc2
& .\.venv-yc2\Scripts\python.exe -m pip install -r .\requirements.txt
& .\.venv-yc2\Scripts\python.exe -m playwright install chromium
```

Nếu thiếu `cookies.json` hoặc phiên Facebook hết hạn, mở Chromium để đăng nhập:

```powershell
$env:HEADLESS = '0'
$env:COOKIES_OUT = Join-Path $PWD 'cookies.json'
& .\.venv-yc2\Scripts\python.exe .\login.py
```

Sau khi đăng nhập trong Chromium, quay lại PowerShell và nhấn Enter để lưu phiên. Giữ `cookies.json` trên máy.

## 3. Chạy thử 100 bài rồi nâng lên 10.000

Chọn một trong hai lệnh. Mỗi lệnh tạo một thư mục chạy riêng.

```powershell
.\run_yc2_trial.ps1 -TargetPosts 100
.\run_yc2_trial.ps1 -TargetPosts 10000
```

Với lượt lớn, kiểm tra log có `Target posts for this run: 10000`. Ghi lại đường dẫn ở dòng `Run directory:`. Khi thoát, crawler in `YC2 result` cùng số bài mới, bài trùng, bài thiếu caption, ID/URL không hợp lệ và metadata còn thiếu trong lần thực thi. Nếu Facebook vẫn phản hồi nhưng crawler không ghi được bài mới, crawler phát hiện đứng tiến độ và có thể mở lại phiên. Khi đủ bài và kiểm định qua, script in `Verified 10000 unique posts`. Sau 10–15 phút, có thể lấy số bài mới mỗi phút để ước tính thời gian còn lại.

## 4. Tiếp tục sau khi dừng hoặc crash

Thay đường dẫn mẫu bằng đúng thư mục ở dòng `Run directory:` của lượt trước. Mục tiêu vẫn là tổng số bài của cả lượt.

```powershell
$run = '.\.runs\yc2_trial_YYYYMMDD_HHMMSS_mmm'
.\run_yc2_trial.ps1 -RunDirectory $run -TargetPosts 10000
```

Giữ nguyên thư mục chạy, đặc biệt là `posts.jsonl` và `yc2_checkpoint.json`. Crawler lưu checkpoint sau khi xử lý xong một trang. Nếu bị ngắt giữa trang, crawler có thể đọc lại trang đó và bỏ qua các bài đã ghi theo ID bài chuẩn. Crawler đọc được ID GraphQL cũ nếu ID khớp URL của bài trong đúng nhóm. Chẳng hạn, nếu đã lưu 3.200 bài, lượt tiếp theo chỉ cần thêm 6.800 bài duy nhất. Dùng thư mục chạy mới nếu lượt cũ được tạo trước khi có trường `date` và `author`.

## 5. Kiểm tra và sao chép file nộp

Mỗi dòng là một bài, với năm trường theo thứ tự sau. Ngày dùng định dạng `YYYY/MM/DD` theo giờ Việt Nam. Nếu Facebook thiếu ngày hoặc tác giả, trường tương ứng nhận `null`.

```json
{"post_id":"123456789","url":"https://www.facebook.com/groups/322453387859386/posts/123456789/","caption":"至是書成宋濂為序以進賜名曰昭鑑錄以頒賜諸","date":"2026/12/10","author":"ABC"}
```

Script lưu `validation.json` cạnh `posts.jsonl`. Xem `unique_posts` để biết số bài duy nhất và `complete_posts` để biết số bài có đủ dữ liệu cả năm trường. Báo cáo cũng ghi số ngày, tác giả thiếu và số dòng có lỗi. Có thể chạy kiểm định riêng trên một lượt đã dừng:

```powershell
$run = '.\.runs\yc2_trial_YYYYMMDD_HHMMSS_mmm'
& .\.venv-yc2\Scripts\python.exe .\validate_yc2.py (Join-Path $run 'posts.jsonl') --report (Join-Path $run 'validation.json')
```

Đối chiếu một số bài gốc ở đầu, giữa và cuối lượt với caption, ngày và tác giả. Sau khi lượt thử in `Verified 10000 unique posts`, dùng đúng đường dẫn lượt đó để kiểm tra mẫu và sao chép:

```powershell
$run = '.\.runs\yc2_trial_YYYYMMDD_HHMMSS_mmm'
$source = Join-Path $run 'posts.jsonl'
Get-Content -LiteralPath $source -Encoding UTF8 -TotalCount 1 | ConvertFrom-Json
New-Item -ItemType Directory -Path '.\output' -Force | Out-Null
Copy-Item -LiteralPath $source -Destination '.\output\19127616-test-10000-records.jsonl'
```

Khi lượt thử 10.000 đã kiểm tra được việc dừng và chạy tiếp, có thể nâng mục tiêu cùng lượt lên 200.000 bằng `-RunDirectory $run -TargetPosts 200000`. Nếu không còn bài truy cập được trước mốc, giữ kết quả thực tế và báo số bài còn thiếu.

Để kiểm thử checkpoint và bộ đếm bằng dữ liệu giả lập, chạy từ thư mục `yc2`.

```powershell
& .\.venv-yc2\Scripts\python.exe -m unittest discover -s . -p 'test_*.py' -v
```

## 6. Chạy YC2 bằng Docker

Trong Bash, từ thư mục `projectCK/yc2`, đặt `cookies.json` đã tạo ở bước 2 vào thư mục đang đứng. Dùng cùng thư mục `data` khi chạy lại để giữ checkpoint.

```bash
mkdir -p data
cp cookies.json data/cookies.json
docker build -t projectck-yc2 .
docker run --rm \
  --mount "type=bind,source=${PWD}/data,target=/data" \
  -e GROUP_URL=https://www.facebook.com/groups/322453387859386/ \
  -e YC2_JSONL_ONLY=1 -e TARGET_POSTS=10000 projectck-yc2
```

Kết quả nằm ở `data/posts.jsonl` và checkpoint ở `data/yc2_checkpoint.json`. Mã crawler mẫu của thầy nằm trong [code.zip](../reference/code.zip).
