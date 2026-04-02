from flask import Flask, render_template, request, redirect, session, flash, url_for
import sqlite3
from datetime import datetime, timedelta
import hashlib
import secrets
import re
from functools import wraps
import html

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# ===== CSRF Protection =====
def generate_csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(16)
    return session['csrf_token']

def csrf_protect(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.method == 'POST':
            token = request.form.get('csrf_token')
            if not token or token != session.get('csrf_token'):
                flash('CSRF token không hợp lệ', 'error')
                return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ===== DATABASE =====
def get_db():
    conn = sqlite3.connect("dorm.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    # Tạo bảng
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT,
            sinh_vien_id INTEGER
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS phong (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            so_phong TEXT UNIQUE,
            loai TEXT,
            suc_chua INTEGER,
            trang_thai TEXT,
            gia_tien INTEGER,
            so_nguoi_hien_tai INTEGER DEFAULT 0
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS sinh_vien (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ten TEXT,
            mssv TEXT UNIQUE,
            email TEXT,
            sdt TEXT,
            phong_id INTEGER,
            gioitinh TEXT,
            nam_sinh INTEGER,
            dia_chi TEXT,
            trang_thai TEXT DEFAULT 'Chờ duyệt'
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS dang_ky_cho (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sinh_vien_id INTEGER,
            phong_id INTEGER,
            ten_sinh_vien TEXT,
            mssv TEXT,
            email TEXT,
            sdt TEXT,
            gioitinh TEXT,
            nam_sinh INTEGER,
            dia_chi TEXT,
            ngay_dang_ky DATE,
            trang_thai TEXT DEFAULT 'Chờ duyệt',
            ghi_chu TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS hop_dong (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sinh_vien_id INTEGER,
            phong_id INTEGER,
            ngay_bat_dau DATE,
            ngay_ket_thuc DATE,
            so_thang INTEGER,
            tong_tien INTEGER,
            trang_thai TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS phi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sinh_vien_id INTEGER,
            phong_id INTEGER,
            loai_phi TEXT,
            so_tien INTEGER,
            thang_nam TEXT,
            trang_thai TEXT,
            ngay_thanh_toan DATE
        )
    ''')
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        salt = secrets.token_hex(16)
        hashed = hashlib.sha256(f"123{salt}".encode()).hexdigest() + ":" + salt
        c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                  ("admin", hashed, "admin"))
    conn.commit()
    conn.close()

init_db()

# ===== HÀM TIỆN ÍCH =====
def verify_password(password, hashed):
    if ':' not in hashed:
        return hashlib.sha256(password.encode()).hexdigest() == hashed
    hash_val, salt = hashed.split(':')
    return hash_val == hashlib.sha256(f"{password}{salt}".encode()).hexdigest()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user' not in session:
            flash('Vui lòng đăng nhập', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def get_so_ho_so_cho(phong_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM dang_ky_cho WHERE phong_id=? AND trang_thai='Chờ duyệt'", (phong_id,))
    count = c.fetchone()[0]
    conn.close()
    return count

def get_so_ho_so_cho_all():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM dang_ky_cho WHERE trang_thai='Chờ duyệt'")
    count = c.fetchone()[0]
    conn.close()
    return count

def sinh_vien_da_co_hop_dong(sinh_vien_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM hop_dong WHERE sinh_vien_id=? AND trang_thai='Hoạt động'", (sinh_vien_id,))
    exists = c.fetchone() is not None
    conn.close()
    return exists

def escape_html(s):
    if s is None:
        return ''
    return html.escape(str(s))

# ===== ROUTES =====
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("user", "").strip()
        password = request.form.get("pass", "").strip()
        
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        user = c.fetchone()
        conn.close()
        
        if user and verify_password(password, user['password']):
            session.permanent = True
            session['user'] = username
            session['role'] = user['role']
            session['user_id'] = user['id']
            generate_csrf_token()
            if user['role'] == 'admin':
                return redirect(url_for('admin_page', page='dashboard'))
            else:
                return redirect(url_for('student_page', page='dashboard'))
        else:
            flash('Sai tài khoản hoặc mật khẩu', 'error')
            return redirect(url_for('login'))
    
    return render_template('login.html', title='Đăng nhập')

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        confirm = request.form.get("confirm_password", "").strip()
        
        if len(username) < 4 or not re.match(r'^[a-zA-Z0-9_]+$', username):
            flash('Tên đăng nhập không hợp lệ', 'error')
            return redirect(url_for('register'))
        if len(password) < 6:
            flash('Mật khẩu phải có ít nhất 6 ký tự', 'error')
            return redirect(url_for('register'))
        if password != confirm:
            flash('Mật khẩu xác nhận không khớp', 'error')
            return redirect(url_for('register'))
        
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id FROM users WHERE username=?", (username,))
        if c.fetchone():
            flash('Tên đăng nhập đã tồn tại', 'error')
            conn.close()
            return redirect(url_for('register'))
        salt = secrets.token_hex(16)
        hashed = hashlib.sha256(f"{password}{salt}".encode()).hexdigest() + ":" + salt
        c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                  (username, hashed, "student"))
        conn.commit()
        conn.close()
        flash('Đăng ký thành công! Vui lòng đăng nhập', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', title='Đăng ký')

@app.route("/change_password", methods=["GET", "POST"])
@login_required
@csrf_protect
def change_password():
    if request.method == "POST":
        old_pass = request.form.get("old_password", "").strip()
        new_pass = request.form.get("new_password", "").strip()
        confirm = request.form.get("confirm_password", "").strip()
        if len(new_pass) < 6:
            flash('Mật khẩu mới phải có ít nhất 6 ký tự', 'error')
            return redirect(url_for('change_password'))
        if new_pass != confirm:
            flash('Mật khẩu xác nhận không khớp', 'error')
            return redirect(url_for('change_password'))
        
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=?", (session['user'],))
        user = c.fetchone()
        if not verify_password(old_pass, user['password']):
            flash('Mật khẩu cũ không đúng', 'error')
            conn.close()
            return redirect(url_for('change_password'))
        salt = secrets.token_hex(16)
        hashed = hashlib.sha256(f"{new_pass}{salt}".encode()).hexdigest() + ":" + salt
        c.execute("UPDATE users SET password=? WHERE id=?", (hashed, user['id']))
        conn.commit()
        conn.close()
        flash('Đổi mật khẩu thành công', 'success')
        if session['role'] == 'admin':
            return redirect(url_for('admin_page', page='dashboard'))
        else:
            return redirect(url_for('student_page', page='dashboard'))
    
    return render_template('change_password.html', title='Đổi mật khẩu')

@app.route("/admin", methods=["GET", "POST"])
@login_required
@csrf_protect
def admin_page():
    if session.get('role') != 'admin':
        flash('Bạn không có quyền truy cập', 'error')
        return redirect(url_for('login'))
    
    page = request.args.get('page', 'dashboard')
    so_ho_so_cho = get_so_ho_so_cho_all()
    
    if request.method == 'POST':
        if page == 'phong_add':
            so_phong = escape_html(request.form.get('so_phong'))
            loai = escape_html(request.form.get('loai'))
            suc_chua = request.form.get('suc_chua')
            gia_tien = request.form.get('gia_tien')
            trang_thai = escape_html(request.form.get('trang_thai'))
            try:
                suc_chua = int(suc_chua)
                gia_tien = int(gia_tien)
            except:
                flash('Dữ liệu không hợp lệ', 'error')
                return redirect(url_for('admin_page', page='phong'))
            conn = get_db()
            c = conn.cursor()
            try:
                c.execute("INSERT INTO phong (so_phong, loai, suc_chua, gia_tien, trang_thai) VALUES (?, ?, ?, ?, ?)",
                          (so_phong, loai, suc_chua, gia_tien, trang_thai))
                conn.commit()
                flash('Thêm phòng thành công', 'success')
            except Exception:
                flash('Lỗi: Dữ liệu không hợp lệ hoặc trùng số phòng', 'error')
            conn.close()
            return redirect(url_for('admin_page', page='phong'))
    
    if page == 'dashboard':
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM phong")
        tong_phong = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM sinh_vien")
        tong_sv = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM hop_dong WHERE trang_thai='Hoạt động'")
        hop_dong_active = c.fetchone()[0]
        c.execute("SELECT COALESCE(SUM(so_tien), 0) FROM phi WHERE trang_thai='Chưa thanh toán'")
        tong_no = c.fetchone()[0]
        conn.close()
        stats = {
            'tong_phong': tong_phong,
            'tong_sv': tong_sv,
            'hop_dong_active': hop_dong_active,
            'tong_no': tong_no
        }
        return render_template('admin.html', title='Admin', page='dashboard',
                               stats=stats, so_ho_so_cho=so_ho_so_cho)
    
    elif page == 'phong':
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM phong ORDER BY so_phong")
        rows = c.fetchall()
        conn.close()
        data = []
        for row in rows:
            row_dict = dict(row)
            row_dict['so_ho_so_cho'] = get_so_ho_so_cho(row['id'])
            data.append(row_dict)
        return render_template('admin.html', title='Quản lý Phòng', page='phong',
                               data=data, so_ho_so_cho=so_ho_so_cho)
    
    elif page == 'phong_delete':
        phong_id = request.args.get('id')
        conn = get_db()
        c = conn.cursor()
        c.execute("DELETE FROM phong WHERE id=?", (phong_id,))
        conn.commit()
        conn.close()
        flash('Xóa phòng thành công', 'success')
        return redirect(url_for('admin_page', page='phong'))
    
    elif page == 'approve':
        conn = get_db()
        c = conn.cursor()
        c.execute("""
            SELECT dk.*, p.so_phong, p.suc_chua, p.so_nguoi_hien_tai, p.gia_tien
            FROM dang_ky_cho dk
            LEFT JOIN phong p ON dk.phong_id = p.id
            WHERE dk.trang_thai = 'Chờ duyệt'
            ORDER BY dk.id DESC
        """)
        registrations = c.fetchall()
        conn.close()
        return render_template('admin.html', title='Duyệt hồ sơ', page='approve',
                               registrations=registrations, so_ho_so_cho=so_ho_so_cho)
    
    elif page == 'approve_yes':
        reg_id = request.args.get('id')
        conn = get_db()
        c = conn.cursor()
        try:
            c.execute("SELECT * FROM dang_ky_cho WHERE id=?", (reg_id,))
            reg = c.fetchone()
            if reg:
                c.execute("SELECT suc_chua, so_nguoi_hien_tai, gia_tien FROM phong WHERE id=?", (reg['phong_id'],))
                phong = c.fetchone()
                if phong and phong['so_nguoi_hien_tai'] >= phong['suc_chua']:
                    flash('Phòng đã đủ người, không thể duyệt thêm!', 'error')
                    conn.close()
                    return redirect(url_for('admin_page', page='approve'))
                
                c.execute("UPDATE sinh_vien SET phong_id=?, trang_thai='Đã duyệt' WHERE id=?", 
                         (reg['phong_id'], reg['sinh_vien_id']))
                c.execute("UPDATE phong SET so_nguoi_hien_tai = so_nguoi_hien_tai + 1 WHERE id=?", 
                         (reg['phong_id'],))
                c.execute("UPDATE dang_ky_cho SET trang_thai='Đã duyệt', ghi_chu='Đã duyệt' WHERE id=?", 
                         (reg_id,))
                
                ngay_bat_dau = datetime.now().date()
                ngay_ket_thuc = ngay_bat_dau + timedelta(days=180)
                so_thang = 6
                tong_tien = phong['gia_tien'] * so_thang
                c.execute("""
                    INSERT INTO hop_dong (sinh_vien_id, phong_id, ngay_bat_dau, ngay_ket_thuc, so_thang, tong_tien, trang_thai)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (reg['sinh_vien_id'], reg['phong_id'], ngay_bat_dau, ngay_ket_thuc, so_thang, tong_tien, 'Hoạt động'))
                
                conn.commit()
                flash('Duyệt hồ sơ thành công, hợp đồng 6 tháng đã được tạo', 'success')
        except Exception:
            flash('Lỗi xử lý', 'error')
        finally:
            conn.close()
        return redirect(url_for('admin_page', page='approve'))
    
    elif page == 'approve_no':
        reg_id = request.args.get('id')
        conn = get_db()
        c = conn.cursor()
        c.execute("UPDATE dang_ky_cho SET trang_thai='Từ chối', ghi_chu='Từ chối' WHERE id=?", (reg_id,))
        conn.commit()
        conn.close()
        flash('Đã từ chối hồ sơ', 'warning')
        return redirect(url_for('admin_page', page='approve'))
    
    else:
        return render_template('admin.html', title='Admin', page=page, so_ho_so_cho=so_ho_so_cho)

@app.route("/student", methods=["GET", "POST"])
@login_required
@csrf_protect
def student_page():
    if session.get('role') != 'student':
        flash('Bạn không có quyền truy cập', 'error')
        return redirect(url_for('login'))
    
    page = request.args.get('page', 'dashboard')
    so_ho_so_cho = get_so_ho_so_cho_all()
    conn = get_db()
    c = conn.cursor()
    
    c.execute("""
        SELECT sv.* FROM users u 
        LEFT JOIN sinh_vien sv ON u.sinh_vien_id = sv.id 
        WHERE u.username=?
    """, (session['user'],))
    student = c.fetchone()
    
    if student is None:
        student = {'id': None, 'ten': '', 'mssv': '', 'email': '', 'sdt': '',
                   'gioitinh': 'Nam', 'nam_sinh': '', 'dia_chi': ''}
    else:
        student = dict(student)
    
    if request.method == 'POST':
        if page == 'profile_save':
            ten = escape_html(request.form.get('ten', '').strip())
            mssv = escape_html(request.form.get('mssv', '').strip())
            email = escape_html(request.form.get('email', '').strip())
            sdt = escape_html(request.form.get('sdt', '').strip())
            gioitinh = escape_html(request.form.get('gioitinh', '').strip())
            nam_sinh = request.form.get('nam_sinh', '').strip()
            dia_chi = escape_html(request.form.get('dia_chi', '').strip())
            
            if not ten or not mssv or not email or not sdt or not gioitinh or not nam_sinh:
                flash('Vui lòng điền đầy đủ thông tin bắt buộc', 'error')
                conn.close()
                return redirect(url_for('student_page', page='profile'))
            
            try:
                nam_sinh = int(nam_sinh)
            except:
                flash('Năm sinh không hợp lệ', 'error')
                conn.close()
                return redirect(url_for('student_page', page='profile'))
            
            if student['id'] is None:
                c.execute("""
                    INSERT INTO sinh_vien (ten, mssv, email, sdt, gioitinh, nam_sinh, dia_chi)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (ten, mssv, email, sdt, gioitinh, nam_sinh, dia_chi))
                sv_id = c.lastrowid
                c.execute("UPDATE users SET sinh_vien_id=? WHERE username=?", (sv_id, session['user']))
            else:
                c.execute("""
                    UPDATE sinh_vien SET ten=?, mssv=?, email=?, sdt=?, 
                    gioitinh=?, nam_sinh=?, dia_chi=? WHERE id=?
                """, (ten, mssv, email, sdt, gioitinh, nam_sinh, dia_chi, student['id']))
            conn.commit()
            conn.close()
            flash('Cập nhật thông tin thành công', 'success')
            return redirect(url_for('student_page', page='profile'))
        
        elif page == 'register_submit':
            phong_id = request.form.get('phong_id')
            if not phong_id:
                flash('Không xác định được phòng', 'error')
                conn.close()
                return redirect(url_for('student_page', page='register_room'))
            
            if student['id'] is None:
                conn.close()
                flash('Vui lòng cập nhật thông tin cá nhân trước', 'error')
                return redirect(url_for('student_page', page='profile'))
            
            if not student['ten'] or not student['mssv'] or not student['email'] or not student['sdt']:
                conn.close()
                flash('Vui lòng cập nhật đầy đủ thông tin cá nhân', 'error')
                return redirect(url_for('student_page', page='profile'))
            
            if sinh_vien_da_co_hop_dong(student['id']):
                conn.close()
                flash('Bạn đã có hợp đồng đang hoạt động, không thể đăng ký thêm!', 'error')
                return redirect(url_for('student_page', page='dashboard'))
            
            c.execute("SELECT * FROM dang_ky_cho WHERE sinh_vien_id=? AND trang_thai='Chờ duyệt'", 
                      (student['id'],))
            if c.fetchone():
                conn.close()
                flash('Bạn đã có hồ sơ đang chờ duyệt', 'error')
                return redirect(url_for('student_page', page='register_room'))
            
            c.execute("SELECT suc_chua, so_nguoi_hien_tai FROM phong WHERE id=?", (phong_id,))
            phong = c.fetchone()
            if not phong or phong['so_nguoi_hien_tai'] >= phong['suc_chua']:
                conn.close()
                flash('Phòng đã đủ người, không thể đăng ký!', 'error')
                return redirect(url_for('student_page', page='register_room'))
            
            c.execute("""
                INSERT INTO dang_ky_cho 
                (sinh_vien_id, phong_id, ten_sinh_vien, mssv, email, sdt, gioitinh, nam_sinh, dia_chi, ngay_dang_ky)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (student['id'], phong_id, student['ten'], student['mssv'], student['email'],
                  student['sdt'], student['gioitinh'], student['nam_sinh'], student['dia_chi'],
                  datetime.now().date()))
            conn.commit()
            conn.close()
            flash('Đăng ký phòng thành công! Chờ admin duyệt', 'success')
            return redirect(url_for('student_page', page='status'))
    
    if page == 'dashboard':
        conn.close()
        return render_template('student.html', title='Sinh viên', page='dashboard',
                               student=student, so_ho_so_cho=so_ho_so_cho)
    
    elif page == 'profile':
        conn.close()
        return render_template('student.html', title='Thông tin cá nhân', page='profile',
                               student=student, so_ho_so_cho=so_ho_so_cho)
    
    elif page == 'register_room':
        if student['id'] is None:
            conn.close()
            flash('Vui lòng cập nhật thông tin cá nhân trước', 'error')
            return redirect(url_for('student_page', page='profile'))
        
        if not student['ten'] or not student['mssv'] or not student['email'] or not student['sdt']:
            conn.close()
            flash('Vui lòng cập nhật đầy đủ thông tin cá nhân trước khi đăng ký phòng', 'error')
            return redirect(url_for('student_page', page='profile'))
        
        if sinh_vien_da_co_hop_dong(student['id']):
            conn.close()
            flash('Bạn đã có hợp đồng đang hoạt động, không thể đăng ký thêm!', 'error')
            return redirect(url_for('student_page', page='dashboard'))
        
        c.execute("SELECT * FROM dang_ky_cho WHERE sinh_vien_id=? AND trang_thai='Chờ duyệt'", 
                  (student['id'],))
        has_pending = c.fetchone() is not None
        
        c.execute("SELECT * FROM phong WHERE trang_thai != 'Bảo trì' AND so_nguoi_hien_tai < suc_chua ORDER BY so_phong")
        available_rooms = []
        for room in c.fetchall():
            room_dict = dict(room)
            room_dict['so_ho_so_cho'] = get_so_ho_so_cho(room['id'])
            available_rooms.append(room_dict)
        conn.close()
        return render_template('student.html', title='Đăng ký phòng', page='register_room',
                               student=student, available_rooms=available_rooms,
                               has_pending=has_pending, so_ho_so_cho=so_ho_so_cho)
    
    elif page == 'status':
        c.execute("""
            SELECT dk.*, p.so_phong 
            FROM dang_ky_cho dk
            LEFT JOIN phong p ON dk.phong_id = p.id
            WHERE dk.sinh_vien_id=?
            ORDER BY dk.id DESC
        """, (student['id'],))
        registrations = c.fetchall()
        conn.close()
        return render_template('student.html', title='Trạng thái đăng ký', page='status',
                               registrations=registrations, so_ho_so_cho=so_ho_so_cho)
    
    conn.close()
    return render_template('student.html', title='Sinh viên', page=page, student=student, so_ho_so_cho=so_ho_so_cho)

@app.route("/logout")
def logout():
    session.clear()
    flash('Đã đăng xuất', 'success')
    return redirect(url_for('login'))

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5001, debug=False)