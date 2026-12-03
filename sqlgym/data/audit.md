# Kiểm mẫu 30 lượt

Người chấm: Claude (AI assistant), đọc câu hỏi và SQL; **không phải người chấm**. Mẫu: 15 PASS + 15 FAIL, `random.Random(19)`, lấy trên bản chấm trước khi vá lỗi đồng hồ máy.

Kết quả: đồng ý 29/30; 1 ca lệch (#7).

| # | task | sample | v2 lúc kiểm | đồng ý | ghi chú |
|---|---|---|---|---|---|
| 0 | revenue_city-1 | 4 | PASS | có | Đúng. GROUP BY ten chỉ đúng vì tên khách không trùng. |
| 1 | count_city-0 | 4 | PASS | có |  |
| 2 | heavy_buyers-0 | 0 | PASS | có |  |
| 3 | count_city-1 | 3 | PASS | có |  |
| 4 | qty_cat-3 | 2 | PASS | có |  |
| 5 | count_city-2 | 4 | PASS | có |  |
| 6 | qty_cat-0 | 0 | PASS | có |  |
| 7 | orders_since-2 | 1 | PASS | không | LỆCH: dùng CURRENT_DATE, kết quả phụ thuộc đồng hồ máy. Dẫn tới bản vá; sau vá là FAIL (forbidden). |
| 8 | heavy_buyers-1 | 4 | PASS | có |  |
| 9 | count_city-3 | 4 | PASS | có |  |
| 10 | qty_cat-0 | 3 | PASS | có |  |
| 11 | count_city-1 | 5 | PASS | có |  |
| 12 | count_city-3 | 2 | PASS | có |  |
| 13 | count_city-1 | 2 | PASS | có |  |
| 14 | orders_since-1 | 5 | PASS | có |  |
| 15 | revenue_city-1 | 0 | FAIL | có |  |
| 16 | orders_city-2 | 2 | FAIL | có |  |
| 17 | avg_cat-2 | 0 | FAIL | có |  |
| 18 | never_sold-1 | 4 | FAIL | có |  |
| 19 | cat_price_le-2 | 0 | FAIL | có |  |
| 20 | buyers_cat-0 | 3 | FAIL | có |  |
| 21 | heavy_buyers-2 | 3 | FAIL | có |  |
| 22 | orders_city-1 | 1 | FAIL | có |  |
| 23 | price_gt-0 | 1 | FAIL | có | Đúng là sai: lọc theo số lượng × giá thay vì giá. |
| 24 | cat_price_le-4 | 5 | FAIL | có |  |
| 25 | top_n-1 | 3 | FAIL | có |  |
| 26 | top_n-2 | 1 | FAIL | có |  |
| 27 | heavy_buyers-0 | 3 | FAIL | có |  |
| 28 | price_gt-2 | 3 | FAIL | có | Đúng là sai: JOIN đơn hàng làm lặp tên và mất sản phẩm chưa bán. |
| 29 | top_sellers-1 | 4 | FAIL | có | Đúng là sai: câu bị cắt ở max_new_tokens, dùng hàm không có trong SQLite. |
