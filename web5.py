from flask import Flask, request, redirect, session, render_template_string
import sqlite3
from datetime import datetime
import os
import hashlib
import secrets

app = Flask(__name__)
app.secret_key = "dorm_system_2025_secret"

DB_PATH = "dorm.db"

# ===== HÀM MÃ HÓA MẬT KHẨU =====
def hash_password(password):
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
    return f"{salt}${pwd_hash.hex()}"

def verify_password(password, hash_stored):
    try:
        salt, pwd_hash = hash_stored.split('$')
        new_hash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return new_hash.hex() == pwd_hash
    except:
        return False

# ===== KẾT NỐI DATABASE =====
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    
    # Bảng users
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            ho_ten TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Bảng phòng
    c.execute("""
        CREATE TABLE IF NOT EXISTS phong (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            so_phong TEXT NOT NULL,
            loai TEXT,
            suc_chua INTEGER,
            trang_thai TEXT,
            gia_tien INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(user_id, so_phong)
        )
    """)
    
    # Bảng sinh viên
    c.execute("""
        CREATE TABLE IF NOT EXISTS sinh_vien (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            ten TEXT NOT NULL,
            mssv TEXT NOT NULL,
            email TEXT,
            sdt TEXT,
            phong_id INTEGER,
            gioitinh TEXT,
            nam_sinh INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(phong_id) REFERENCES phong(id) ON DELETE SET NULL,
            UNIQUE(user_id, mssv)
        )
    """)
    
    # Bảng vi phạm
    c.execute("""
        CREATE TABLE IF NOT EXISTS vi_pham (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            sinh_vien_id INTEGER NOT NULL,
            phong_id INTEGER NOT NULL,
            loai TEXT,
            mo_ta TEXT,
            muc_do TEXT,
            ngay_vi_pham DATE,
            xu_ly TEXT,
            trang_thai TEXT,
            ghi_chu TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(sinh_vien_id) REFERENCES sinh_vien(id) ON DELETE CASCADE,
            FOREIGN KEY(phong_id) REFERENCES phong(id) ON DELETE CASCADE
        )
    """)
    
    # Index
    c.execute("CREATE INDEX IF NOT EXISTS idx_phong_user ON phong(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_sinhvien_user ON sinh_vien(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_vp_user ON vi_pham(user_id)")
    
    conn.commit()
    conn.close()

def login_required(f):
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

def format_currency(value):
    return f"{value:,.0f}".replace(",", ".")

# ===== CSS =====
STYLE = """
<style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { 
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        min-height: 100vh;
        padding: 20px;
    }
    .container { 
        max-width: 1200px; 
        margin: 0 auto; 
        background: white; 
        padding: 30px; 
        border-radius: 10px; 
        box-shadow: 0 10px 40px rgba(0,0,0,0.3);
    }
    h2 { color: #333; margin-bottom: 30px; border-bottom: 3px solid #667eea; padding-bottom: 10px; }
    h3 { color: #555; margin-top: 25px; margin-bottom: 15px; }
    .header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 30px;
        flex-wrap: wrap;
        gap: 15px;
    }
    .user-info {
        background: #f0f4ff;
        padding: 10px 15px;
        border-radius: 5px;
        font-size: 14px;
    }
    .nav-menu {
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
        margin-bottom: 20px;
    }
    .nav-btn {
        padding: 10px 20px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        border-radius: 5px;
        cursor: pointer;
        text-decoration: none;
        display: inline-block;
        transition: transform 0.2s;
    }
    .nav-btn:hover { transform: translateY(-2px); }
    .logout-btn { background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); }
    form {
        background: #f8f9fa;
        padding: 20px;
        border-radius: 8px;
        margin-bottom: 20px;
        border-left: 5px solid #667eea;
    }
    .form-row {
        display: flex;
        gap: 15px;
        flex-wrap: wrap;
        margin-bottom: 15px;
    }
    .form-group {
        flex: 1;
        min-width: 200px;
    }
    .form-group label {
        display: block;
        margin-bottom: 5px;
        color: #333;
        font-weight: 500;
    }
    input, select, textarea {
        width: 100%;
        padding: 10px;
        border: 1px solid #ddd;
        border-radius: 5px;
        font-family: inherit;
    }
    button {
        padding: 10px 20px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        border-radius: 5px;
        cursor: pointer;
        font-weight: 500;
    }
    .alert {
        padding: 15px;
        border-radius: 5px;
        margin-bottom: 20px;
    }
    .alert-success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
    .alert-error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
    table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 20px;
    }
    th {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 12px;
        text-align: left;
    }
    td {
        padding: 10px;
        border-bottom: 1px solid #eee;
    }
    tr:hover { background: #f8f9fa; }
    .badge {
        display: inline-block;
        padding: 5px 10px;
        border-radius: 20px;
        font-size: 12px;
        font-weight: 500;
    }
    .badge-active { background: #d4edda; color: #155724; }
    .badge-inactive { background: #f8d7da; color: #721c24; }
    .stats {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 20px;
        margin-bottom: 30px;
    }
    .stat-box {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 20px;
        border-radius: 8px;
        text-align: center;
    }
    .stat-number { font-size: 32px; font-weight: bold; }
    .stat-label { font-size: 14px; opacity: 0.9; margin-top: 10px; }
    .login-card {
        max-width: 450px;
        margin: 50px auto;
        background: white;
        padding: 40px;
        border-radius: 10px;
        box-shadow: 0 10px 40px rgba(0,0,0,0.3);
    }
    .login-header {
        text-align: center;
        margin-bottom: 30px;
    }
    .action-btn { padding: 6px 12px; font-size: 12px; margin-right: 5px; }
</style>
"""

# ===== ĐĂNG KÝ =====
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        ho_ten = request.form.get("ho_ten", "").strip()
        password = request.form.get("password", "").strip()
        password_confirm = request.form.get("password_confirm", "").strip()
        
        if not all([username, email, ho_ten, password, password_confirm]):
            return render_template_string(f"""
            <!DOCTYPE html><html><head>{STYLE}</head><body>
            <div class="container"><div class="alert alert-error">❌ Vui lòng điền đầy đủ thông tin!</div>
            <a href="/register" class="nav-btn">← Quay lại</a></div></body></html>
            """)
        if len(password) < 6:
            return render_template_string(f"""
            <!DOCTYPE html><html><head>{STYLE}</head><body>
            <div class="container"><div class="alert alert-error">❌ Mật khẩu phải có ít nhất 6 ký tự!</div>
            <a href="/register" class="nav-btn">← Quay lại</a></div></body></html>
            """)
        if password != password_confirm:
            return render_template_string(f"""
            <!DOCTYPE html><html><head>{STYLE}</head><body>
            <div class="container"><div class="alert alert-error">❌ Mật khẩu không khớp!</div>
            <a href="/register" class="nav-btn">← Quay lại</a></div></body></html>
            """)
        
        try:
            conn = get_db()
            c = conn.cursor()
            c.execute("SELECT id FROM users WHERE username=? OR email=?", (username, email))
            if c.fetchone():
                conn.close()
                return render_template_string(f"""
                <!DOCTYPE html><html><head>{STYLE}</head><body>
                <div class="container"><div class="alert alert-error">❌ Tài khoản hoặc email đã tồn tại!</div>
                <a href="/register" class="nav-btn">← Quay lại</a></div></body></html>
                """)
            pwd_hash = hash_password(password)
            c.execute("INSERT INTO users (username, email, password_hash, ho_ten) VALUES (?, ?, ?, ?)",
                      (username, email, pwd_hash, ho_ten))
            conn.commit()
            conn.close()
            return render_template_string(f"""
            <!DOCTYPE html><html><head>{STYLE}</head><body>
            <div class="container"><div class="alert alert-success">✅ Đăng ký thành công! <a href="/login">Đăng nhập ngay</a></div></div>
            </body></html>
            """)
        except Exception as e:
            return f"<h3>❌ Lỗi: {str(e)}</h3><a href='/register'>← Quay lại</a>"
    
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Đăng ký</title></head><body>
    <div class="login-card">
        <div class="login-header"><h1>🏢 Quản lý Ký túc xá</h1><p>Đăng ký tài khoản mới</p></div>
        <form method="post">
            <div class="form-group"><label>👤 Tài khoản</label><input name="username" placeholder="Tên đăng nhập" required></div>
            <div class="form-group"><label>📧 Email</label><input type="email" name="email" placeholder="Email" required></div>
            <div class="form-group"><label>👨‍💼 Họ tên</label><input name="ho_ten" placeholder="Họ và tên" required></div>
            <div class="form-group"><label>🔐 Mật khẩu (tối thiểu 6 ký tự)</label><input type="password" name="password" placeholder="Mật khẩu" required></div>
            <div class="form-group"><label>🔐 Xác nhận mật khẩu</label><input type="password" name="password_confirm" placeholder="Nhập lại mật khẩu" required></div>
            <button type="submit" style="width:100%; margin-bottom:15px;">Đăng ký</button>
        </form>
        <p style="text-align:center;">Đã có tài khoản? <a href="/login"><strong>Đăng nhập</strong></a></p>
    </div>
    </body></html>
    """)

# ===== ĐĂNG NHẬP =====
@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if not username or not password:
            return render_template_string(f"""
            <!DOCTYPE html><html><head>{STYLE}</head><body>
            <div class="login-card"><div class="alert alert-error">❌ Vui lòng nhập tài khoản và mật khẩu!</div>
            <a href="/login" class="nav-btn" style="display:block; text-align:center;">← Quay lại</a></div>
            </body></html>
            """)
        try:
            conn = get_db()
            c = conn.cursor()
            c.execute("SELECT * FROM users WHERE username=?", (username,))
            user = c.fetchone()
            conn.close()
            if not user or not verify_password(password, user['password_hash']):
                return render_template_string(f"""
                <!DOCTYPE html><html><head>{STYLE}</head><body>
                <div class="login-card"><div class="alert alert-error">❌ Tài khoản hoặc mật khẩu sai!</div>
                <a href="/login" class="nav-btn" style="display:block; text-align:center;">← Quay lại</a></div>
                </body></html>
                """)
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['ho_ten'] = user['ho_ten']
            return redirect("/home")
        except Exception as e:
            return f"<h3>❌ Lỗi: {str(e)}</h3>"
    
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Đăng nhập</title></head><body>
    <div class="login-card">
        <div class="login-header"><h1>🏢 Quản lý Ký túc xá</h1><p>Hệ thống chuyên nghiệp</p></div>
        <form method="post">
            <div class="form-group"><label>👤 Tài khoản</label><input name="username" placeholder="Tên đăng nhập" required autofocus></div>
            <div class="form-group"><label>🔐 Mật khẩu</label><input type="password" name="password" placeholder="Mật khẩu" required></div>
            <button type="submit" style="width:100%; margin-bottom:15px;">Đăng nhập</button>
        </form>
        <p style="text-align:center;">Chưa có tài khoản? <a href="/register"><strong>Đăng ký ngay</strong></a></p>
    </div>
    </body></html>
    """)

# ===== TRANG CHÍNH =====
@app.route("/home")
@login_required
def home():
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    
    c.execute("SELECT * FROM users WHERE id=?", (user_id,))
    user = c.fetchone()
    
    c.execute("SELECT COUNT(*) FROM phong WHERE user_id=?", (user_id,))
    tong_phong = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM sinh_vien WHERE user_id=?", (user_id,))
    tong_sv = c.fetchone()[0]
    
    # Thống kê vi phạm theo mức độ
    c.execute("SELECT muc_do, COUNT(*) FROM vi_pham WHERE user_id=? GROUP BY muc_do", (user_id,))
    vp_stats = c.fetchall()
    vp_nhe = vp_tb = vp_nang = 0
    for row in vp_stats:
        if row['muc_do'] == 'Nhẹ':
            vp_nhe = row[1]
        elif row['muc_do'] == 'Trung bình':
            vp_tb = row[1]
        elif row['muc_do'] == 'Nặng':
            vp_nang = row[1]
    conn.close()
    
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Trang chính</title></head><body>
    <div class="container">
        <div class="header">
            <h2>🏠 Trang Chính của {user['ho_ten']}</h2>
            <div class="user-info">
                👤 {user['ho_ten']} 
                <br><small>Đăng ký: {user['created_at'][:10]}</small>
                <a href="/logout" class="nav-btn logout-btn" style="margin-left:10px; padding:5px 15px;">🚪 Đăng xuất</a>
            </div>
        </div>
        <div style="background:#f0f4ff; padding:20px; border-radius:8px; margin-bottom:30px; border-left:5px solid #667eea;">
            <h3 style="margin-top:0;">✨ Chào mừng {user['ho_ten']}!</h3>
            <p>Đây là không gian riêng của bạn. Bạn có thể quản lý phòng, sinh viên và vi phạm từ đây.</p>
        </div>
        <div class="nav-menu">
            <a href="/phong" class="nav-btn">🏘️ Quản lý Phòng</a>
            <a href="/sinh_vien" class="nav-btn">👨‍🎓 Quản lý Sinh viên</a>
            <a href="/vi_pham" class="nav-btn">⚠️ Vi phạm</a>
        </div>
        <h3>📊 Thống kê tổng quát</h3>
        <div class="stats">
            <div class="stat-box"><div class="stat-number">{tong_phong}</div><div class="stat-label">Tổng phòng</div></div>
            <div class="stat-box"><div class="stat-number">{tong_sv}</div><div class="stat-label">Sinh viên</div></div>
            <div class="stat-box"><div class="stat-number">{vp_nhe}</div><div class="stat-label">Vi phạm nhẹ</div></div>
            <div class="stat-box"><div class="stat-number">{vp_tb}</div><div class="stat-label">Vi phạm trung bình</div></div>
            <div class="stat-box"><div class="stat-number">{vp_nang}</div><div class="stat-label">Vi phạm nặng</div></div>
        </div>
        <div style="background:#fff3cd; padding:15px; border-radius:8px; margin-top:30px; border-left:5px solid #ffc107;">
            <h4 style="color:#856404;">💡 Mẹo sử dụng</h4>
            <ul style="margin:10px 0 0 20px; color:#856404;">
                <li>Sử dụng "Quản lý Phòng" để thêm, sửa, xóa phòng</li>
                <li>"Quản lý Sinh viên" giúp bạn theo dõi tất cả sinh viên</li>
                <li>"Vi phạm" ghi nhận và xử lý các vi phạm của sinh viên</li>
            </ul>
        </div>
    </div>
    </body></html>
    """)

# ===== QUẢN LÝ PHÒNG =====
@app.route("/phong")
@login_required
def phong():
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM phong WHERE user_id=? ORDER BY so_phong", (user_id,))
    data = c.fetchall()
    conn.close()
    
    rows = ""
    for p in data:
        badge = f"<span class='badge badge-{'active' if p['trang_thai'] == 'Trống' else 'inactive'}'>{p['trang_thai']}</span>"
        rows += f"""
        <tr>
            <td>{p['so_phong']}</td>
            <td>{p['loai']}</td>
            <td>{p['suc_chua']}</td>
            <td>{badge}</td>
            <td>{format_currency(p['gia_tien'])} VNĐ</td>
            <td>
                <a href="/phong/edit/{p['id']}" class="nav-btn action-btn">✏️ Sửa</a>
                <a href="/phong/delete/{p['id']}" class="nav-btn action-btn danger" onclick="return confirm('Xác nhận xóa?')">🗑️ Xóa</a>
            </td>
        </tr>
        """
    
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Quản lý Phòng</title></head><body>
    <div class="container">
        <div class="header"><h2>🏘️ Quản lý Phòng ({len(data)} phòng)</h2><a href="/home" class="nav-btn">← Về trang chính</a></div>
        <h3>➕ Thêm Phòng Mới</h3>
        <form action="/phong/add" method="post">
            <div class="form-row">
                <div class="form-group"><label>Số phòng</label><input name="so_phong" placeholder="VD: A101" required></div>
                <div class="form-group"><label>Loại phòng</label>
                    <select name="loai" required><option value="">-- Chọn loại --</option>
                    <option value="2 người">2 người</option><option value="4 người">4 người</option>
                    <option value="6 người">6 người</option><option value="8 người">8 người</option></select>
                </div>
                <div class="form-group"><label>Sức chứa</label><input type="number" name="suc_chua" placeholder="VD: 4" required></div>
            </div>
            <div class="form-row">
                <div class="form-group"><label>Giá tiền (VNĐ/tháng)</label><input type="number" name="gia_tien" placeholder="VD: 500000" required></div>
                <div class="form-group"><label>Trạng thái</label>
                    <select name="trang_thai" required><option value="Trống">Trống</option><option value="Đã đủ">Đã đủ</option><option value="Bảo trì">Bảo trì</option></select>
                </div>
            </div>
            <button type="submit">✅ Thêm phòng</button>
        </form>
        <h3>📋 Danh sách phòng</h3>
        <table border="1"><tr><th>Số phòng</th><th>Loại</th><th>Sức chứa</th><th>Trạng thái</th><th>Giá tiền</th><th>Thao tác</th></tr>
        {rows if rows else "<tr><td colspan='6' style='text-align:center;'>Chưa có dữ liệu</td></tr>"}
        </table>
    </div>
    </body></html>
    """)

@app.route("/phong/add", methods=["POST"])
@login_required
def phong_add():
    user_id = session['user_id']
    so_phong = request.form.get("so_phong", "").strip()
    loai = request.form.get("loai", "").strip()
    suc_chua = request.form.get("suc_chua", "").strip()
    gia_tien = request.form.get("gia_tien", "").strip()
    trang_thai = request.form.get("trang_thai", "").strip()
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("INSERT INTO phong (user_id, so_phong, loai, suc_chua, gia_tien, trang_thai) VALUES (?, ?, ?, ?, ?, ?)",
                  (user_id, so_phong, loai, int(suc_chua), int(gia_tien), trang_thai))
        conn.commit()
        conn.close()
        return redirect("/phong")
    except sqlite3.IntegrityError:
        return "<h3>❌ Lỗi: Số phòng đã tồn tại trong danh sách của bạn!</h3><a href='/phong'>← Quay lại</a>"
    except Exception as e:
        return f"<h3>❌ Lỗi: {str(e)}</h3><a href='/phong'>← Quay lại</a>"

@app.route("/phong/edit/<int:id>")
@login_required
def phong_edit(id):
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM phong WHERE id=? AND user_id=?", (id, user_id))
    p = c.fetchone()
    conn.close()
    if not p:
        return "<h3>❌ Không tìm thấy phòng</h3><a href='/phong'>← Quay lại</a>"
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Sửa phòng</title></head><body>
    <div class="container"><div class="header"><h2>✏️ Sửa phòng {p['so_phong']}</h2><a href="/phong" class="nav-btn">← Quay lại</a></div>
    <form action="/phong/update/{p['id']}" method="post">
        <div class="form-row">
            <div class="form-group"><label>Số phòng</label><input name="so_phong" value="{p['so_phong']}" required></div>
            <div class="form-group"><label>Loại phòng</label>
                <select name="loai" required>
                    <option value="2 người" {'selected' if p['loai']=='2 người' else ''}>2 người</option>
                    <option value="4 người" {'selected' if p['loai']=='4 người' else ''}>4 người</option>
                    <option value="6 người" {'selected' if p['loai']=='6 người' else ''}>6 người</option>
                    <option value="8 người" {'selected' if p['loai']=='8 người' else ''}>8 người</option>
                </select>
            </div>
            <div class="form-group"><label>Sức chứa</label><input type="number" name="suc_chua" value="{p['suc_chua']}" required></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>Giá tiền (VNĐ/tháng)</label><input type="number" name="gia_tien" value="{p['gia_tien']}" required></div>
            <div class="form-group"><label>Trạng thái</label>
                <select name="trang_thai" required>
                    <option value="Trống" {'selected' if p['trang_thai']=='Trống' else ''}>Trống</option>
                    <option value="Đã đủ" {'selected' if p['trang_thai']=='Đã đủ' else ''}>Đã đủ</option>
                    <option value="Bảo trì" {'selected' if p['trang_thai']=='Bảo trì' else ''}>Bảo trì</option>
                </select>
            </div>
        </div>
        <button type="submit">💾 Cập nhật</button>
    </form>
    </div></body></html>
    """)

@app.route("/phong/update/<int:id>", methods=["POST"])
@login_required
def phong_update(id):
    user_id = session['user_id']
    so_phong = request.form.get("so_phong", "").strip()
    loai = request.form.get("loai", "").strip()
    suc_chua = request.form.get("suc_chua", "").strip()
    gia_tien = request.form.get("gia_tien", "").strip()
    trang_thai = request.form.get("trang_thai", "").strip()
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("UPDATE phong SET so_phong=?, loai=?, suc_chua=?, gia_tien=?, trang_thai=? WHERE id=? AND user_id=?",
                  (so_phong, loai, int(suc_chua), int(gia_tien), trang_thai, id, user_id))
        conn.commit()
        conn.close()
        return redirect("/phong")
    except Exception as e:
        return f"<h3>❌ Lỗi: {str(e)}</h3><a href='/phong'>← Quay lại</a>"

@app.route("/phong/delete/<int:id>")
@login_required
def phong_delete(id):
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM phong WHERE id=? AND user_id=?", (id, user_id))
    if not c.fetchone():
        conn.close()
        return "<h3>❌ Không tìm thấy phòng</h3><a href='/phong'>← Quay lại</a>"
    c.execute("DELETE FROM phong WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/phong")

# ===== QUẢN LÝ SINH VIÊN =====
@app.route("/sinh_vien")
@login_required
def sinh_vien():
    user_id = session['user_id']
    page = request.args.get('page', 1, type=int)
    per_page = 50
    offset = (page - 1) * per_page
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM sinh_vien WHERE user_id=?", (user_id,))
    total = c.fetchone()[0]
    c.execute("""
        SELECT sv.*, p.so_phong FROM sinh_vien sv LEFT JOIN phong p ON sv.phong_id = p.id
        WHERE sv.user_id = ? ORDER BY sv.id DESC LIMIT ? OFFSET ?
    """, (user_id, per_page, offset))
    data = c.fetchall()
    conn.close()
    
    total_pages = (total + per_page - 1) // per_page
    
    rows = ""
    for sv in data:
        phong_info = sv['so_phong'] if sv['so_phong'] else "Chưa có"
        rows += f"""
        <tr>
            <td>{sv['ten']}</td>
            <td>{sv['mssv']}</td>
            <td>{sv['email']}</td>
            <td>{sv['sdt']}</td>
            <td>{phong_info}</td>
            <td>{sv['gioitinh']}</td>
            <td>
                <a href="/sinh_vien/view/{sv['id']}" class="nav-btn action-btn">👁️ Xem</a>
                <a href="/sinh_vien/edit/{sv['id']}" class="nav-btn action-btn">✏️ Sửa</a>
                <a href="/sinh_vien/delete/{sv['id']}" class="nav-btn action-btn danger" onclick="return confirm('Xác nhận xóa?')">🗑️ Xóa</a>
            </td>
        </tr>
        """
    
    pagination = ""
    if total_pages > 1:
        pagination = f"<div style='margin-top:20px;text-align:center;'>"
        if page > 1:
            pagination += f"<a href='/sinh_vien?page={page-1}' class='nav-btn'>← Trang trước</a> "
        pagination += f"<span style='margin:0 10px;'>Trang {page}/{total_pages}</span> "
        if page < total_pages:
            pagination += f"<a href='/sinh_vien?page={page+1}' class='nav-btn'>Trang sau →</a>"
        pagination += "</div>"
    
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Quản lý Sinh viên</title></head><body>
    <div class="container">
        <div class="header"><h2>👨‍🎓 Quản lý Sinh viên (Tổng: {total} người)</h2><a href="/home" class="nav-btn">← Về trang chính</a></div>
        <h3>➕ Thêm Sinh viên Mới</h3>
        <form action="/sinh_vien/add" method="post">
            <div class="form-row">
                <div class="form-group"><label>Tên sinh viên</label><input name="ten" placeholder="Nhập tên" required></div>
                <div class="form-group"><label>MSSV</label><input name="mssv" placeholder="Mã số sinh viên" required></div>
                <div class="form-group"><label>Email</label><input type="email" name="email" placeholder="Email" required></div>
            </div>
            <div class="form-row">
                <div class="form-group"><label>SĐT</label><input name="sdt" placeholder="0901234567" required></div>
                <div class="form-group"><label>Giới tính</label><select name="gioitinh" required><option value="">-- Chọn --</option><option value="Nam">Nam</option><option value="Nữ">Nữ</option></select></div>
                <div class="form-group"><label>Năm sinh</label><input type="number" name="nam_sinh" placeholder="2005" required></div>
            </div>
            <button type="submit">✅ Thêm sinh viên</button>
        </form>
        <h3>📋 Danh sách sinh viên</h3>
        <table border="1"><tr><th>Tên</th><th>MSSV</th><th>Email</th><th>SĐT</th><th>Phòng</th><th>Giới tính</th><th>Thao tác</th></tr>
        {rows if rows else "<tr><td colspan='7' style='text-align:center;'>Chưa có dữ liệu</td></tr>"}
        </table>
        {pagination}
    </div>
    </body></html>
    """)

@app.route("/sinh_vien/add", methods=["POST"])
@login_required
def sinh_vien_add():
    user_id = session['user_id']
    ten = request.form.get("ten", "").strip()
    mssv = request.form.get("mssv", "").strip()
    email = request.form.get("email", "").strip()
    sdt = request.form.get("sdt", "").strip()
    gioitinh = request.form.get("gioitinh", "").strip()
    nam_sinh = request.form.get("nam_sinh", "").strip()
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("INSERT INTO sinh_vien (user_id, ten, mssv, email, sdt, gioitinh, nam_sinh) VALUES (?, ?, ?, ?, ?, ?, ?)",
                  (user_id, ten, mssv, email, sdt, gioitinh, int(nam_sinh)))
        conn.commit()
        conn.close()
        return redirect("/sinh_vien")
    except sqlite3.IntegrityError:
        return "<h3>❌ Lỗi: MSSV đã tồn tại trong danh sách của bạn!</h3><a href='/sinh_vien'>← Quay lại</a>"
    except Exception as e:
        return f"<h3>❌ Lỗi: {str(e)}</h3><a href='/sinh_vien'>← Quay lại</a>"

@app.route("/sinh_vien/view/<int:id>")
@login_required
def sinh_vien_view(id):
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT sv.*, p.so_phong FROM sinh_vien sv LEFT JOIN phong p ON sv.phong_id = p.id
        WHERE sv.id=? AND sv.user_id=?
    """, (id, user_id))
    sv = c.fetchone()
    conn.close()
    if not sv:
        return "<h3>❌ Không tìm thấy sinh viên</h3>"
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Hồ sơ sinh viên</title></head><body>
    <div class="container"><h2>📋 Hồ sơ: {sv['ten']}</h2>
    <table border="1" style="width:50%; margin-bottom:30px;">
        <tr><td><strong>Tên:</strong></td><td>{sv['ten']}</td></tr>
        <tr><td><strong>MSSV:</strong></td><td>{sv['mssv']}</td></tr>
        <tr><td><strong>Email:</strong></td><td>{sv['email']}</td></tr>
        <tr><td><strong>SĐT:</strong></td><td>{sv['sdt']}</td></tr>
        <tr><td><strong>Giới tính:</strong></td><td>{sv['gioitinh']}</td></tr>
        <tr><td><strong>Năm sinh:</strong></td><td>{sv['nam_sinh']}</td></tr>
        <tr><td><strong>Phòng:</strong></td><td>{sv['so_phong'] if sv['so_phong'] else 'Chưa có'}</td></tr>
    </table>
    <a href="/sinh_vien" class="nav-btn">← Quay lại</a>
    </div></body></html>
    """)

@app.route("/sinh_vien/edit/<int:id>")
@login_required
def sinh_vien_edit(id):
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM sinh_vien WHERE id=? AND user_id=?", (id, user_id))
    sv = c.fetchone()
    conn.close()
    if not sv:
        return "<h3>❌ Không tìm thấy sinh viên</h3><a href='/sinh_vien'>← Quay lại</a>"
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Sửa sinh viên</title></head><body>
    <div class="container"><div class="header"><h2>✏️ Sửa sinh viên {sv['ten']}</h2><a href="/sinh_vien" class="nav-btn">← Quay lại</a></div>
    <form action="/sinh_vien/update/{sv['id']}" method="post">
        <div class="form-row">
            <div class="form-group"><label>Tên sinh viên</label><input name="ten" value="{sv['ten']}" required></div>
            <div class="form-group"><label>MSSV</label><input name="mssv" value="{sv['mssv']}" required></div>
            <div class="form-group"><label>Email</label><input type="email" name="email" value="{sv['email']}" required></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>SĐT</label><input name="sdt" value="{sv['sdt']}" required></div>
            <div class="form-group"><label>Giới tính</label>
                <select name="gioitinh" required><option value="Nam" {'selected' if sv['gioitinh']=='Nam' else ''}>Nam</option><option value="Nữ" {'selected' if sv['gioitinh']=='Nữ' else ''}>Nữ</option></select>
            </div>
            <div class="form-group"><label>Năm sinh</label><input type="number" name="nam_sinh" value="{sv['nam_sinh']}" required></div>
        </div>
        <button type="submit">💾 Cập nhật</button>
    </form>
    </div></body></html>
    """)

@app.route("/sinh_vien/update/<int:id>", methods=["POST"])
@login_required
def sinh_vien_update(id):
    user_id = session['user_id']
    ten = request.form.get("ten", "").strip()
    mssv = request.form.get("mssv", "").strip()
    email = request.form.get("email", "").strip()
    sdt = request.form.get("sdt", "").strip()
    gioitinh = request.form.get("gioitinh", "").strip()
    nam_sinh = request.form.get("nam_sinh", "").strip()
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("UPDATE sinh_vien SET ten=?, mssv=?, email=?, sdt=?, gioitinh=?, nam_sinh=? WHERE id=? AND user_id=?",
                  (ten, mssv, email, sdt, gioitinh, int(nam_sinh), id, user_id))
        conn.commit()
        conn.close()
        return redirect("/sinh_vien")
    except Exception as e:
        return f"<h3>❌ Lỗi: {str(e)}</h3><a href='/sinh_vien'>← Quay lại</a>"

@app.route("/sinh_vien/delete/<int:id>")
@login_required
def sinh_vien_delete(id):
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM sinh_vien WHERE id=? AND user_id=?", (id, user_id))
    if not c.fetchone():
        conn.close()
        return "<h3>❌ Không tìm thấy sinh viên</h3><a href='/sinh_vien'>← Quay lại</a>"
    c.execute("DELETE FROM sinh_vien WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/sinh_vien")

# ===== QUẢN LÝ VI PHẠM =====
@app.route("/vi_pham")
@login_required
def vi_pham():
    user_id = session['user_id']
    page = request.args.get('page', 1, type=int)
    per_page = 50
    offset = (page - 1) * per_page
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM vi_pham WHERE user_id=?", (user_id,))
    total = c.fetchone()[0]
    c.execute("""
        SELECT vp.*, sv.ten AS ten_sv, sv.mssv, p.so_phong
        FROM vi_pham vp
        LEFT JOIN sinh_vien sv ON vp.sinh_vien_id = sv.id
        LEFT JOIN phong p ON vp.phong_id = p.id
        WHERE vp.user_id = ?
        ORDER BY vp.id DESC
        LIMIT ? OFFSET ?
    """, (user_id, per_page, offset))
    data = c.fetchall()
    
    # Lấy danh sách sinh viên và phòng cho dropdown
    c.execute("SELECT id, ten, mssv FROM sinh_vien WHERE user_id=?", (user_id,))
    students = c.fetchall()
    c.execute("SELECT id, so_phong FROM phong WHERE user_id=?", (user_id,))
    rooms = c.fetchall()
    conn.close()
    
    total_pages = (total + per_page - 1) // per_page
    
    rows = ""
    for vp in data:
        muc_do_badge = ""
        if vp['muc_do'] == 'Nhẹ':
            muc_do_badge = "<span class='badge badge-active'>Nhẹ</span>"
        elif vp['muc_do'] == 'Trung bình':
            muc_do_badge = "<span class='badge' style='background:#fff3cd;color:#856404;'>Trung bình</span>"
        else:
            muc_do_badge = "<span class='badge badge-inactive'>Nặng</span>"
        
        trang_thai_badge = f"<span class='badge badge-{'active' if vp['trang_thai'] == 'Đã xử lý' else 'unpaid'}'>" + vp['trang_thai'] + "</span>"
        
        rows += f"""
        <tr>
            <td>{vp['id']}</td>
            <td>{vp['ten_sv']} ({vp['mssv']})</td>
            <td>{vp['so_phong']}</td>
            <td>{vp['loai']}</td>
            <td>{vp['mo_ta']}</td>
            <td>{muc_do_badge}</td>
            <td>{vp['ngay_vi_pham']}</td>
            <td>{vp['xu_ly']}</td>
            <td>{trang_thai_badge}</td>
            <td>
                <a href="/vi_pham/edit/{vp['id']}" class="nav-btn action-btn">✏️ Sửa</a>
                <a href="/vi_pham/delete/{vp['id']}" class="nav-btn action-btn danger" onclick="return confirm('Xóa vi phạm?')">🗑️ Xóa</a>
            </td>
        </tr>
        """
    
    student_options = ""
    for sv in students:
        student_options += f"<option value='{sv['id']}'>{sv['ten']} ({sv['mssv']})</option>"
    
    room_options = ""
    for p in rooms:
        room_options += f"<option value='{p['id']}'>{p['so_phong']}</option>"
    
    pagination = ""
    if total_pages > 1:
        pagination = f"<div style='margin-top:20px;text-align:center;'>"
        if page > 1:
            pagination += f"<a href='/vi_pham?page={page-1}' class='nav-btn'>← Trang trước</a> "
        pagination += f"<span style='margin:0 10px;'>Trang {page}/{total_pages}</span> "
        if page < total_pages:
            pagination += f"<a href='/vi_pham?page={page+1}' class='nav-btn'>Trang sau →</a>"
        pagination += "</div>"
    
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Quản lý Vi phạm</title></head><body>
    <div class="container">
        <div class="header"><h2>⚠️ Quản lý vi phạm (Tổng: {total})</h2><a href="/home" class="nav-btn">← Về trang chính</a></div>
        
        <h3>➕ Thêm vi phạm mới</h3>
        <form action="/vi_pham/add" method="post">
            <div class="form-row">
                <div class="form-group"><label>Sinh viên</label><select name="sinh_vien_id" required><option value="">-- Chọn sinh viên --</option>{student_options}</select></div>
                <div class="form-group"><label>Phòng</label><select name="phong_id" required><option value="">-- Chọn phòng --</option>{room_options}</select></div>
            </div>
            <div class="form-row">
                <div class="form-group"><label>Loại vi phạm</label><input type="text" name="loai" placeholder="VD: Ồn ào, Hút thuốc..." required></div>
                <div class="form-group"><label>Mức độ</label><select name="muc_do" required><option value="Nhẹ">Nhẹ</option><option value="Trung bình">Trung bình</option><option value="Nặng">Nặng</option></select></div>
                <div class="form-group"><label>Ngày vi phạm</label><input type="date" name="ngay_vi_pham" required></div>
            </div>
            <div class="form-row">
                <div class="form-group"><label>Xử lý</label><input type="text" name="xu_ly" placeholder="VD: Nhắc nhở, Cảnh cáo..." required></div>
                <div class="form-group"><label>Trạng thái</label><select name="trang_thai" required><option value="Chưa xử lý">Chưa xử lý</option><option value="Đã xử lý">Đã xử lý</option></select></div>
            </div>
            <div class="form-group"><label>Mô tả chi tiết</label><textarea name="mo_ta" rows="2" required></textarea></div>
            <div class="form-group"><label>Ghi chú</label><textarea name="ghi_chu" rows="2"></textarea></div>
            <button type="submit">✅ Thêm vi phạm</button>
        </form>
        
        <h3>📋 Danh sách vi phạm</h3>
        <table border="1">
            <tr><th>ID</th><th>Sinh viên</th><th>Phòng</th><th>Loại</th><th>Mô tả</th><th>Mức độ</th><th>Ngày vi phạm</th><th>Xử lý</th><th>Trạng thái</th><th>Thao tác</th></tr>
            {rows if rows else "<tr><td colspan='10' style='text-align:center;'>Chưa có vi phạm</td></tr>"}
        </table>
        {pagination}
    </div>
    </body></html>
    """)

@app.route("/vi_pham/add", methods=["POST"])
@login_required
def vi_pham_add():
    user_id = session['user_id']
    sinh_vien_id = request.form.get("sinh_vien_id")
    phong_id = request.form.get("phong_id")
    loai = request.form.get("loai")
    mo_ta = request.form.get("mo_ta")
    muc_do = request.form.get("muc_do")
    ngay_vi_pham = request.form.get("ngay_vi_pham")
    xu_ly = request.form.get("xu_ly")
    trang_thai = request.form.get("trang_thai")
    ghi_chu = request.form.get("ghi_chu", "")
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id FROM sinh_vien WHERE id=? AND user_id=?", (sinh_vien_id, user_id))
        if not c.fetchone():
            conn.close()
            return "<h3>❌ Sinh viên không hợp lệ</h3><a href='/vi_pham'>← Quay lại</a>"
        c.execute("SELECT id FROM phong WHERE id=? AND user_id=?", (phong_id, user_id))
        if not c.fetchone():
            conn.close()
            return "<h3>❌ Phòng không hợp lệ</h3><a href='/vi_pham'>← Quay lại</a>"
        c.execute("""
            INSERT INTO vi_pham (user_id, sinh_vien_id, phong_id, loai, mo_ta, muc_do, ngay_vi_pham, xu_ly, trang_thai, ghi_chu)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, sinh_vien_id, phong_id, loai, mo_ta, muc_do, ngay_vi_pham, xu_ly, trang_thai, ghi_chu))
        conn.commit()
        conn.close()
        return redirect("/vi_pham")
    except Exception as e:
        return f"<h3>❌ Lỗi: {str(e)}</h3><a href='/vi_pham'>← Quay lại</a>"

@app.route("/vi_pham/edit/<int:id>")
@login_required
def vi_pham_edit(id):
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM vi_pham WHERE id=? AND user_id=?", (id, user_id))
    vp = c.fetchone()
    if not vp:
        conn.close()
        return "<h3>❌ Không tìm thấy vi phạm</h3><a href='/vi_pham'>← Quay lại</a>"
    c.execute("SELECT id, ten, mssv FROM sinh_vien WHERE user_id=?", (user_id,))
    students = c.fetchall()
    c.execute("SELECT id, so_phong FROM phong WHERE user_id=?", (user_id,))
    rooms = c.fetchall()
    conn.close()
    
    student_options = ""
    for sv in students:
        selected = "selected" if sv['id'] == vp['sinh_vien_id'] else ""
        student_options += f"<option value='{sv['id']}' {selected}>{sv['ten']} ({sv['mssv']})</option>"
    room_options = ""
    for p in rooms:
        selected = "selected" if p['id'] == vp['phong_id'] else ""
        room_options += f"<option value='{p['id']}' {selected}>{p['so_phong']}</option>"
    
    return render_template_string(f"""
    <!DOCTYPE html><html><head>{STYLE}<title>Sửa vi phạm</title></head><body>
    <div class="container"><div class="header"><h2>✏️ Sửa vi phạm #{vp['id']}</h2><a href="/vi_pham" class="nav-btn">← Quay lại</a></div>
    <form action="/vi_pham/update/{vp['id']}" method="post">
        <div class="form-row">
            <div class="form-group"><label>Sinh viên</label><select name="sinh_vien_id" required>{student_options}</select></div>
            <div class="form-group"><label>Phòng</label><select name="phong_id" required>{room_options}</select></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>Loại vi phạm</label><input type="text" name="loai" value="{vp['loai']}" required></div>
            <div class="form-group"><label>Mức độ</label><select name="muc_do" required><option value="Nhẹ" {'selected' if vp['muc_do']=='Nhẹ' else ''}>Nhẹ</option><option value="Trung bình" {'selected' if vp['muc_do']=='Trung bình' else ''}>Trung bình</option><option value="Nặng" {'selected' if vp['muc_do']=='Nặng' else ''}>Nặng</option></select></div>
            <div class="form-group"><label>Ngày vi phạm</label><input type="date" name="ngay_vi_pham" value="{vp['ngay_vi_pham']}" required></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>Xử lý</label><input type="text" name="xu_ly" value="{vp['xu_ly']}" required></div>
            <div class="form-group"><label>Trạng thái</label><select name="trang_thai" required><option value="Chưa xử lý" {'selected' if vp['trang_thai']=='Chưa xử lý' else ''}>Chưa xử lý</option><option value="Đã xử lý" {'selected' if vp['trang_thai']=='Đã xử lý' else ''}>Đã xử lý</option></select></div>
        </div>
        <div class="form-group"><label>Mô tả chi tiết</label><textarea name="mo_ta" rows="2" required>{vp['mo_ta']}</textarea></div>
        <div class="form-group"><label>Ghi chú</label><textarea name="ghi_chu" rows="2">{vp['ghi_chu'] or ''}</textarea></div>
        <button type="submit">💾 Cập nhật</button>
    </form>
    </div></body></html>
    """)

@app.route("/vi_pham/update/<int:id>", methods=["POST"])
@login_required
def vi_pham_update(id):
    user_id = session['user_id']
    sinh_vien_id = request.form.get("sinh_vien_id")
    phong_id = request.form.get("phong_id")
    loai = request.form.get("loai")
    mo_ta = request.form.get("mo_ta")
    muc_do = request.form.get("muc_do")
    ngay_vi_pham = request.form.get("ngay_vi_pham")
    xu_ly = request.form.get("xu_ly")
    trang_thai = request.form.get("trang_thai")
    ghi_chu = request.form.get("ghi_chu", "")
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id FROM vi_pham WHERE id=? AND user_id=?", (id, user_id))
        if not c.fetchone():
            conn.close()
            return "<h3>❌ Không tìm thấy vi phạm</h3><a href='/vi_pham'>← Quay lại</a>"
        c.execute("""
            UPDATE vi_pham SET
                sinh_vien_id=?, phong_id=?, loai=?, mo_ta=?, muc_do=?, ngay_vi_pham=?, xu_ly=?, trang_thai=?, ghi_chu=?
            WHERE id=? AND user_id=?
        """, (sinh_vien_id, phong_id, loai, mo_ta, muc_do, ngay_vi_pham, xu_ly, trang_thai, ghi_chu, id, user_id))
        conn.commit()
        conn.close()
        return redirect("/vi_pham")
    except Exception as e:
        return f"<h3>❌ Lỗi: {str(e)}</h3><a href='/vi_pham'>← Quay lại</a>"

@app.route("/vi_pham/delete/<int:id>")
@login_required
def vi_pham_delete(id):
    user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM vi_pham WHERE id=? AND user_id=?", (id, user_id))
    if not c.fetchone():
        conn.close()
        return "<h3>❌ Không tìm thấy vi phạm</h3><a href='/vi_pham'>← Quay lại</a>"
    c.execute("DELETE FROM vi_pham WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/vi_pham")

# ===== LOGOUT =====
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ===== RUN =====
if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        init_db()
    else:
        init_db()  # đảm bảo bảng tồn tại (không ảnh hưởng dữ liệu cũ)
    
    # Tạo tài khoản demo nếu chưa có
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        print("⏳ Tạo tài khoản demo...")
        pwd = hash_password("123456")
        c.execute("INSERT INTO users (username, email, password_hash, ho_ten) VALUES (?, ?, ?, ?)",
                  ("admin", "admin@dorm.com", pwd, "Quản trị viên"))
        conn.commit()
        print("✅ Tài khoản demo: admin / 123456")
    conn.close()
    
    print("\n🚀 Ứng dụng Quản lý Ký túc xá (phiên bản rút gọn)")
    print("📌 Các module: Phòng, Sinh viên, Vi phạm")
    app.run(host='0.0.0.0', port=5001, debug=True)