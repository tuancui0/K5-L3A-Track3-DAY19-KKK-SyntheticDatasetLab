"""SQLGym: môi trường nhỏ để model viết SQL trên database cửa hàng (dữ liệu giả).

reset(seed) -> task, step(output) -> kết quả chạy trên DB nhìn thấy, verify nằm ở verifier.py.
"""
import random
import sqlite3
from datetime import date, timedelta

SCHEMA = """CREATE TABLE san_pham(id INTEGER PRIMARY KEY, ten TEXT, danh_muc TEXT, gia INTEGER);
CREATE TABLE khach_hang(id INTEGER PRIMARY KEY, ten TEXT, thanh_pho TEXT);
CREATE TABLE don_hang(id INTEGER PRIMARY KEY, khach_id INTEGER, san_pham_id INTEGER, so_luong INTEGER, ngay TEXT);"""

SCHEMA_NOTE = """-- san_pham.danh_muc: 'Đồ uống', 'Bánh kẹo', 'Gia dụng', 'Văn phòng phẩm'
-- san_pham.gia: giá một đơn vị, VND
-- khach_hang.thanh_pho: 'Hà Nội', 'Đà Nẵng', 'Cần Thơ', 'Huế'
-- don_hang.khach_id -> khach_hang.id, don_hang.san_pham_id -> san_pham.id
-- don_hang.ngay: dạng 'YYYY-MM-DD', trong năm 2025"""

CATS = ["Đồ uống", "Bánh kẹo", "Gia dụng", "Văn phòng phẩm"]
CITIES = ["Hà Nội", "Đà Nẵng", "Cần Thơ", "Huế"]
PRODUCTS = ["Trà xanh", "Cà phê", "Nước cam", "Sữa đậu", "Bánh quy", "Kẹo dừa", "Mè xửng",
            "Bánh pía", "Nồi cơm", "Ấm đun", "Chảo", "Quạt bàn", "Bút bi", "Vở kẻ", "Thước", "Kéo"]
PEOPLE = ["An", "Bình", "Chi", "Dũng", "Giang", "Hà", "Khánh", "Lan", "Minh", "Nam", "Oanh",
          "Phúc", "Quân", "Sơn", "Trang", "Uyên", "Vy", "Yến"]
# Giá và ngưỡng trong đề lấy cùng lưới 50.000 để snapshot nào cũng có giá trị nằm đúng biên.
PRICES = [50000 * i for i in range(1, 11)]
DATES = ["2025-03-01", "2025-06-01", "2025-09-01"]

VISIBLE_SNAPSHOT = 0
TIE_SNAPSHOT = 106   # mọi đơn có so_luong = 1, tạo nhiều tổng bằng nhau để kiểm khoá phụ
HIDDEN_SNAPSHOTS = [101, 102, 103, 104, 105, TIE_SNAPSHOT]


def build_db(snapshot: int) -> sqlite3.Connection:
    """Database xác định theo snapshot. Thứ tự chèn bị xáo để bắt câu thiếu ORDER BY."""
    r = random.Random(snapshot)
    con = sqlite3.connect(":memory:")
    con.executescript(SCHEMA)

    names = PRODUCTS[:]
    r.shuffle(names)
    ids = r.sample(range(1, 100), len(names))
    products = []
    for i, (pid, name) in enumerate(zip(ids, names)):
        cat = CATS[PRODUCTS.index(name) // 4]
        products.append((pid, name, cat, r.choice(PRICES)))
    con.executemany("INSERT INTO san_pham VALUES (?,?,?,?)", products)

    people = PEOPLE[:]
    r.shuffle(people)
    cids = r.sample(range(1, 100), len(people))
    cities = CITIES + [r.choice(CITIES) for _ in range(len(people) - len(CITIES))]
    con.executemany("INSERT INTO khach_hang VALUES (?,?,?)", zip(cids, people, cities))

    sellable = [p[0] for p in products][:-3]   # 3 sản phẩm không bao giờ có đơn
    buyers = cids[:-3]                          # 3 khách không bao giờ mua
    orders = []
    boundary = [date.fromisoformat(d) for d in DATES]
    for oid in r.sample(range(1, 1000), 70):
        day = date(2025, 1, 1) + timedelta(days=r.randrange(365))
        if len(orders) < 2 * len(boundary):     # vài đơn rơi đúng ngày biên
            day = boundary[len(orders) % len(boundary)]
        orders.append((oid, r.choice(buyers), r.choice(sellable), 1 if snapshot == TIE_SNAPSHOT else r.randint(1, 9), day.isoformat()))
    con.executemany("INSERT INTO don_hang VALUES (?,?,?,?,?)", orders)
    con.commit()
    return con


# (template, độ khó, danh sách tham số, câu hỏi, SQL tham chiếu, có xét thứ tự)
_J = "don_hang d JOIN san_pham s ON s.id = d.san_pham_id"
_K = "don_hang d JOIN khach_hang k ON k.id = d.khach_id"
TEMPLATES = [
    ("count_city", "dễ", [{"c": c} for c in CITIES],
     "Có bao nhiêu khách hàng ở thành phố '{c}'? Trả về một số.",
     "SELECT COUNT(*) FROM khach_hang WHERE thanh_pho = '{c}'", False),
    ("price_gt", "dễ", [{"x": x} for x in (150000, 250000, 350000)],
     "Liệt kê tên các sản phẩm có giá lớn hơn {x} đồng. Chỉ trả về cột ten.",
     "SELECT ten FROM san_pham WHERE gia > {x}", False),
    ("cat_price_le", "dễ", [{"c": c, "x": x} for c in CATS for x in (300000, 450000)],
     "Liệt kê tên và giá các sản phẩm thuộc danh mục '{c}' có giá không quá {x} đồng. Trả về ten, gia.",
     "SELECT ten, gia FROM san_pham WHERE danh_muc = '{c}' AND gia <= {x}", False),
    ("top_n", "vừa", [{"n": n} for n in (2, 3, 5, 7)],
     "Cho {n} sản phẩm đắt nhất, giá giảm dần, nếu bằng giá thì tên tăng dần. Trả về ten, gia.",
     "SELECT ten, gia FROM san_pham ORDER BY gia DESC, ten ASC LIMIT {n}", True),
    ("orders_since", "dễ", [{"d": d} for d in DATES],
     "Có bao nhiêu đơn hàng từ ngày {d} trở đi (tính cả ngày đó)? Trả về một số.",
     "SELECT COUNT(*) FROM don_hang WHERE ngay >= '{d}'", False),
    ("avg_cat", "vừa", [{"x": x} for x in (0, 100000, 200000)],
     "Chỉ xét các sản phẩm có giá lớn hơn {x} đồng: tính giá trung bình theo từng danh mục. Trả về danh_muc, gia_tb.",
     "SELECT danh_muc, AVG(gia) FROM san_pham WHERE gia > {x} GROUP BY danh_muc", False),
    ("qty_cat", "vừa", [{"c": c} for c in CATS],
     "Tổng số lượng đã bán của các sản phẩm thuộc danh mục '{c}' là bao nhiêu? Trả về một số.",
     "SELECT SUM(d.so_luong) FROM " + _J + " WHERE s.danh_muc = '{c}'", False),
    ("orders_city", "vừa", [{"d": d} for d in DATES],
     "Đếm số đơn hàng trước ngày {d} theo thành phố của khách hàng. Trả về thanh_pho, so_don.",
     "SELECT k.thanh_pho, COUNT(*) FROM " + _K + " WHERE d.ngay < '{d}' GROUP BY k.thanh_pho", False),
    ("buyers_cat", "vừa", [{"c": c} for c in CATS],
     "Liệt kê tên các khách hàng đã từng mua sản phẩm thuộc danh mục '{c}', mỗi tên một lần. Chỉ trả về ten.",
     "SELECT DISTINCT k.ten FROM " + _K + " JOIN san_pham s ON s.id = d.san_pham_id WHERE s.danh_muc = '{c}'", False),
    ("never_sold", "khó", [{"x": x} for x in (0, 100000)],
     "Liệt kê tên các sản phẩm có giá lớn hơn {x} đồng và chưa từng có đơn hàng nào. Chỉ trả về ten.",
     "SELECT ten FROM san_pham WHERE gia > {x} AND id NOT IN (SELECT san_pham_id FROM don_hang)", False),
    ("revenue_city", "khó", [{"c": c} for c in CITIES],
     "Với mỗi khách hàng ở '{c}' đã từng mua, tính tổng tiền đã mua (số lượng nhân giá). Trả về ten, tong_tien.",
     "SELECT k.ten, SUM(d.so_luong * s.gia) FROM " + _K + " JOIN san_pham s ON s.id = d.san_pham_id WHERE k.thanh_pho = '{c}' GROUP BY k.id, k.ten", False),
    ("heavy_buyers", "khó", [{"n": n} for n in (3, 4, 5)],
     "Liệt kê tên các khách hàng có nhiều hơn {n} đơn hàng. Chỉ trả về ten.",
     "SELECT k.ten FROM " + _K + " GROUP BY k.id, k.ten HAVING COUNT(*) > {n}", False),
    ("top_sellers", "khó", [{"d": d} for d in DATES],
     "Tính từ ngày {d} trở đi, cho 3 sản phẩm bán được tổng số lượng nhiều nhất, giảm dần, nếu bằng nhau thì tên tăng dần. Trả về ten, tong_sl.",
     "SELECT s.ten, SUM(d.so_luong) AS t FROM " + _J + " WHERE d.ngay >= '{d}' GROUP BY s.id, s.ten ORDER BY t DESC, s.ten ASC LIMIT 3", True),
]


def all_tasks():
    tasks = []
    for name, level, params, question, gold, ordered in TEMPLATES:
        for i, p in enumerate(params):
            tasks.append({"task_id": f"{name}-{i}", "template": name, "level": level,
                          "question": question.format(**p), "gold_sql": gold.format(**p),
                          "ordered": ordered})
    return tasks


SYSTEM = ("Bạn viết truy vấn SQLite. Trả lời bằng đúng một câu lệnh SELECT đặt trong "
          "```sql ... ```, không giải thích.")


def messages(task):
    user = f"{SCHEMA}\n{SCHEMA_NOTE}\n\nCâu hỏi: {task['question']}"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


class SQLEnv:
    """reset(seed) -> task; step(output) -> verdict. Một lượt = một câu trả lời."""

    def __init__(self):
        self.tasks = all_tasks()
        self.task = None

    def reset(self, seed: int):
        self.task = self.tasks[seed % len(self.tasks)]
        return {"task_id": self.task["task_id"], "messages": messages(self.task)}

    def step(self, output: str):
        from verifier import verify
        return verify(self.task, output)
