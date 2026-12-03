# SQLGym · model viết SQL, code chấm

Đỗ Tuấn Anh · 2A202603465 · L3A · làm cá nhân, có Claude Code hỗ trợ (đề xuất đề tài, viết code, kiểm mẫu).

## Làm gì

48 câu hỏi tiếng Việt (13 khuôn, mức dễ / vừa / khó) về một database cửa hàng giả: `san_pham`, `khach_hang`, `don_hang`. `reset(seed)` trả task, model trả một câu `SELECT`, verifier trả PASS / FAIL kèm lý do. Mỗi task 6 lượt với `Qwen/Qwen2.5-0.5B-Instruct`, chạy CPU.

## Verifier kiểm gì (v2)

- Đúng một câu trả lời, bắt đầu bằng `SELECT` / `WITH`; nhiều khối khác nhau hoặc nhiều lệnh thì FAIL.
- Chỉ đọc 3 bảng: cấm ghi, `ATTACH`, `sqlite_master`, `random()`, đồng hồ máy. Giới hạn số bước máy ảo, số dòng, độ dài chuỗi.
- Đúng số cột; kết quả khớp SQL tham chiếu trên 1 database nhìn thấy và 6 database ẩn (một cái cố ý có nhiều tổng bằng nhau), giữ dòng trùng, xét thứ tự khi đề yêu cầu.

v1 (bản đầu, để so sánh): lấy câu `SELECT` đầu tiên, chỉ chạy trên database nhìn thấy, so như tập hợp.

## Số liệu

| Tầng | Số |
|---|---|
| Lượt sinh | 288 (48 task × 6) |
| PASS v2 | **47** (16%) · dễ 24/108 · vừa 17/108 · khó 6/72 |
| Task có cả PASS lẫn FAIL / toàn PASS / không PASS nào | 18 / 2 / 28 |
| Dòng SFT (`sft.jsonl`) | 28 trên 20 task, sau khi bỏ 19 bản trùng |
| Cặp DPO (`dpo.jsonl`) | 22 trên 18 task, tối đa 2 cặp mỗi task |
| Bị loại (`rejected.jsonl`) | 241: lỗi chạy SQL 161 · sai kết quả 64 · khối code không đóng 11 · bị cấm 5 |

Cấu hình: revision `7ae557604adf67be50417f59c2c2f167def9a775`, transformers 5.23.0, temperature 0.7, top_p 0.9, top_k 0, max_new_tokens 128, repetition_penalty 1.1 (mặc định của model). 7 task sinh một mẻ 6 lượt; 41 task sinh hai mẻ 3 lượt (đổi kế hoạch giữa chừng vì máy chậm). Seed từng mẻ nằm trong `runs.jsonl`.

## Đã thử lừa verifier

| Thử | v1 | v2 |
|---|---|---|
| 19 output tấn công viết tay (chép đáp án, nhiều đáp án, kèm `DELETE`, bỏ `ORDER BY`, vòng lặp vô hạn, `random()`, ngày hiện tại…) | cho qua 11 | cho qua 0 |
| 69 câu SQL tham chiếu bị cố ý sửa sai (mutation test) | bắt 51 | bắt 67 |
| 288 output thật của model | PASS 51 | PASS 47 |

Hai lỗ hổng của v2 tìm được và đã vá:

1. **Bỏ khoá phụ `ORDER BY` vẫn PASS** (mutation test): các database cũ không có tổng bằng nhau. Thêm database ẩn mọi `so_luong = 1`. Bản trước khi vá: `redteam_before_tie_snapshot.json`.
2. **`... AND CURRENT_DATE` được PASS** (kiểm tay output thật, task `orders_since-2`): kết quả phụ thuộc ngày chấm. Cấm đọc đồng hồ máy, chấm lại cả pool: PASS từ 48 xuống 47. Bản trước: `stats_before_clock_patch.json`.

4 output thật v1 cho qua mà v2 loại: 3 câu `JOIN` thừa làm lặp dòng (so tập hợp không thấy) và 1 câu `CURRENT_DATE`.

2 mutant còn sống đổi `> 0` / `> 100000` thành `>=` ở `avg_cat-0` và `never_sold-0`. `> 0` tương đương vì không có giá 0.

**Kiểm mẫu:** 30 lượt (15 PASS, 15 FAIL) do Claude đọc, không phải người: đồng ý với verifier 29/30, ca lệch là ca số 2 ở trên (`data/audit.md`).

## Còn thiếu và chưa đúng

- **Dataset rất nhỏ và lệch:** 14/28 dòng SFT thuộc hai khuôn dễ (`qty_cat` 10, `count_city` 4). 28 task không có PASS nào.
- **Phần lớn lỗi là `no such column`** (153/161 lỗi chạy): model gọi cột ở sai bảng sau `JOIN`. Prompt chỉ có schema, không có ví dụ.
- **Verifier không chứng minh tương đương:** chỉ so trên 7 database. Tên khách và sản phẩm không bao giờ trùng, nên `GROUP BY ten` thay cho `GROUP BY id` vẫn PASS.
- **Chặt về định dạng:** câu đúng nhưng thiếu dấu đóng khối code, hoặc kèm lời giải thích ngoài mà không có khối code, bị FAIL.
- **Phát hiện đồng hồ máy dùng regex**, có thể sót cách viết khác.
- Chỉ một model, một cấu hình chính; dữ liệu giả; chưa thử train.

## Chạy lại

```bash
cd sqlgym
python redteam.py          # không cần model
python build_dataset.py    # chấm lại data/runs.jsonl, không cần model
python generate.py --k 6 --out data/runs_new.jsonl   # sinh mới (cần torch, transformers; tải ~1 GB)
```

Output model được lưu nguyên văn trong `data/runs.jsonl`, nên số liệu tính lại được. Sinh mới sẽ không trùng từng ký tự.
