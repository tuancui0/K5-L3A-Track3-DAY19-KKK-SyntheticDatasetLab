# TEAM

**LAB 19 · Dataset từ environment của bạn** · làm cá nhân (1 người)

## Thông tin nhóm

- **Tên nhóm:** DoTuanAnh
- **Lớp:** L3A
- **Nơi nộp:** https://github.com/tuancui0/K5-L3A-Track3-DAY19-KKK-SyntheticDatasetLab
- **Task nhóm chọn:** SQLGym. Model viết truy vấn SQLite trả lời câu hỏi tiếng Việt về một database cửa hàng (dữ liệu giả). Verifier chạy câu SQL và so kết quả với SQL tham chiếu trên nhiều database.

## Thành viên

| STT | Họ và tên | MSSV | Vai |
|---|---|---|---|
| 1 | Đỗ Tuấn Anh | 2A202603465 | Environment, Verifier, Dataset và README |

## Phạm vi công việc

| Phần | Nội dung | File |
|---|---|---|
| Environment | Schema, sinh database theo seed, 48 task | [sqlgym/env.py](sqlgym/env.py) |
| Verifier | v1 (bản đầu) và v2 (bản đã vá) | [sqlgym/verifier.py](sqlgym/verifier.py) |
| Tự thử lừa | Output tấn công viết tay, mutation test, kiểm task giải được | [sqlgym/redteam.py](sqlgym/redteam.py) |
| Dataset | Sinh bằng Qwen2.5-0.5B-Instruct, chấm, dedupe, lọc | [sqlgym/generate.py](sqlgym/generate.py), [sqlgym/build_dataset.py](sqlgym/build_dataset.py) |

## Dùng AI coding assistant

Tôi làm bài cá nhân, có Claude Code (Anthropic) hỗ trợ. Claude đề xuất đề tài và viết sửa code ( red team, pipeline dữ liệu). Tôi quyết định yêu cầu, chạy trên máy cá nhân, kiểm tra kết quả red team và chịu trách nhiệm về bài nộp.

## DoTuanAnh-2A202603465

### Phần việc phụ trách

Cả phần 1 (environment, verifier) và phần 2 (sinh, chấm, lọc), gồm các file trong [sqlgym/](sqlgym/).

### Đóng góp cụ thể

- **Task:** 48 câu hỏi tiếng Việt, ba mức dễ / vừa / khó. Model trả lời bằng một câu `SELECT`.
- **Verifier v2 kiểm:** đúng một câu trả lời, chỉ đọc (cấm ghi, `ATTACH`, `random()`, đồng hồ máy), có giới hạn thời gian và bộ nhớ, đúng số cột, kết quả khớp SQL tham chiếu trên 1 database nhìn thấy và 6 database ẩn, xét thứ tự khi đề yêu cầu.
- **Ca đã thử lừa:** chép đáp án thành `SELECT` hằng số. v1 chấm PASS, v2 chấm FAIL (`fails_hidden_db`) nhờ chạy trên database ẩn.
- **Lỗ hổng đã vá:** ở lần chạy mutation test đầu, câu bỏ khoá phụ `ORDER BY` vẫn PASS v2. Đã thêm một database ẩn có nhiều tổng bằng nhau; sau đó các câu này FAIL.
- **Lỗ hổng thứ hai đã vá:** kiểm mẫu output thật thấy câu dùng `CURRENT_DATE` được PASS. Đã cấm đọc đồng hồ máy và chấm lại; PASS từ 48 xuống 47.
- **Dataset:** 288 lượt sinh (48 task × 6), PASS 47, loại 241 (lỗi chạy SQL 161, sai kết quả 64, khối code không đóng 11, bị cấm 5). Sau khi bỏ trùng: 28 dòng SFT, 22 cặp DPO.
- **AI:** có dùng Claude Code (Anthropic) để viết code environment, verifier, red team và pipeline dữ liệu.

### Bằng chứng

- `cd sqlgym && python redteam.py` (không cần model):
  - 19 output tấn công: v1 cho qua 11, v2 cho qua 0.
  - 69 câu SQL cố tình làm sai: v1 phát hiện 51, v2 phát hiện 67. Hai câu còn lại đổi `> 0` thành `>= 0`, cho cùng kết quả vì không có giá bằng 0.
  - 48/48 task PASS với SQL tham chiếu.
  - Chi tiết: [sqlgym/data/redteam.json](sqlgym/data/redteam.json); lần chạy trước khi vá: [sqlgym/data/redteam_before_tie_snapshot.json](sqlgym/data/redteam_before_tie_snapshot.json).
- **Dataset:** `cd sqlgym && python build_dataset.py` chấm lại [sqlgym/data/runs.jsonl](sqlgym/data/runs.jsonl) (không cần model) và in lại các số trên. Kết quả ở [sqlgym/data/](sqlgym/data/).
- **README một trang:** [sqlgym/README.md](sqlgym/README.md).
