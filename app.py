from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response, abort
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2
from psycopg2.extras import RealDictCursor
from config import Config
import os
from datetime import datetime
import json
import cv2
import face_recognition
import numpy as np
import base64
import pandas as pd
from typing import List, Dict, Any

# ─────────────────────────────────────────────
#  App & Extensions Setup
# ─────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Admin login required to access this page.'
login_manager.login_message_category = 'danger'


# ─────────────────────────────────────────────
#  Admin User Model (Flask-Login)
# ─────────────────────────────────────────────
class AdminUser(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username


@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    if not conn:
        return None
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT id, username FROM admin WHERE id = %s", (user_id,))
    admin = cur.fetchone()
    cur.close()
    conn.close()
    if admin:
        return AdminUser(admin['id'], admin['username'])
    return None


# ─────────────────────────────────────────────
#  Database Helper
# ─────────────────────────────────────────────
def get_db_connection():
    try:
        conn = psycopg2.connect(
            host=app.config['DB_HOST'],
            port=app.config['DB_PORT'],
            user=app.config['DB_USER'],
            password=app.config['DB_PASSWORD'],
            dbname=app.config['DB_NAME']
        )
        return conn
    except Exception as e:
        print(f"DB Connection Error: {e}")
        return None


# ─────────────────────────────────────────────
#  Public Routes
# ─────────────────────────────────────────────

@app.route('/')
def index():
    """Welcome / landing page — always public."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('welcome.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        conn = get_db_connection()
        if not conn:
            flash('Database connection error. Try again.', 'danger')
            return render_template('login.html')

        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT * FROM admin WHERE username = %s", (username,))
        admin = cur.fetchone()
        cur.close()
        conn.close()

        if admin and check_password_hash(admin['password_hash'], password):
            user_obj = AdminUser(admin['id'], admin['username'])
            login_user(user_obj, remember=True)
            flash(f"Welcome back, {admin['username']}!", 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Public student self-registration. Admins are redirected to dashboard."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        roll_number = request.form.get('roll_number', '').strip()
        name = request.form.get('name', '').strip()
        department = request.form.get('department', '').strip()
        face_image_data = request.form.get('face_image_data', '')

        if not all([roll_number, name, department, face_image_data]):
            flash('All fields and facial biometrics are required.', 'danger')
            return redirect(url_for('register'))

        try:
            header, encoded = face_image_data.split(",", 1)
            img_data = base64.b64decode(encoded)
            nparr = np.frombuffer(img_data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

            # CLAHE Enhancement
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            l = clahe.apply(l)
            enhanced = cv2.merge((l, a, b))
            enhanced_rgb = cv2.cvtColor(cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR), cv2.COLOR_BGR2RGB)

            face_locations = face_recognition.face_locations(enhanced_rgb, number_of_times_to_upsample=2, model="hog")
            if not face_locations:
                face_locations = face_recognition.face_locations(rgb_img, number_of_times_to_upsample=1, model="hog")
            if not face_locations:
                face_locations = face_recognition.face_locations(rgb_img, number_of_times_to_upsample=2, model="hog")

            if not face_locations:
                flash('No face detected. Ensure good lighting and face the camera directly.', 'danger')
                return redirect(url_for('register'))

            if len(face_locations) > 1:
                flash('Multiple faces detected. Only one person should be in the frame.', 'danger')
                return redirect(url_for('register'))

            encodings = face_recognition.face_encodings(rgb_img, face_locations)
            if not encodings:
                flash('Could not process face. Ensure good lighting and try again.', 'danger')
                return redirect(url_for('register'))

            face_encoding_json = json.dumps(encodings[0].tolist())

            conn = get_db_connection()
            if not conn:
                flash('Database connection failed.', 'danger')
                return redirect(url_for('register'))

            cur = conn.cursor()
            cur.execute("SELECT id FROM students WHERE roll_number = %s", (roll_number,))
            if cur.fetchone():
                flash(f'Roll Number {roll_number} is already registered.', 'danger')
                cur.close()
                conn.close()
                return redirect(url_for('register'))

            cur.execute(
                "INSERT INTO students (roll_number, name, department, face_encoding, photo_data, status) "
                "VALUES (%s, %s, %s, %s, %s, 'pending')",
                (roll_number, name, department, face_encoding_json, face_image_data)
            )
            conn.commit()
            cur.close()
            conn.close()

            flash(f' {name}, your registration is submitted! An admin will review and approve it shortly.', 'success')
            return redirect(url_for('register'))

        except Exception as e:
            print(f"Registration Error: {e}")
            flash('An error occurred. Please try again.', 'danger')
            return redirect(url_for('register'))

    return render_template('register.html')


# ─────────────────────────────────────────────
#  Admin-Only Routes  (@login_required)
# ─────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()
    if not conn:
        flash('Database connection error.', 'danger')
        return render_template('dashboard.html',
                               total_students=0, pending_count=0, today_present=0,
                               attendance_percent=0, recent_logs=[],
                               today_date=datetime.now().strftime('%B %d, %Y'),
                               weekly_labels=json.dumps([]), weekly_data=json.dumps([]))

    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute("SELECT COUNT(*) as count FROM students WHERE status='approved'")
    total_students = cur.fetchone()['count']

    cur.execute("SELECT COUNT(*) as count FROM students WHERE status='pending'")
    pending_count = cur.fetchone()['count']

    today_str = datetime.now().strftime('%Y-%m-%d')
    cur.execute("SELECT COUNT(DISTINCT student_id) as count FROM attendance WHERE date = %s", (today_str,))
    today_present = cur.fetchone()['count']

    attendance_percent = int((today_present / total_students) * 100) if total_students > 0 else 0

    cur.execute('''
        SELECT s.roll_number, s.name, s.department, a.time, a.subject
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        WHERE a.date = %s
        ORDER BY a.time DESC LIMIT 10
    ''', (today_str,))
    recent_logs = cur.fetchall()

    cur.execute('''
        SELECT date, COUNT(DISTINCT student_id) as count
        FROM attendance GROUP BY date ORDER BY date DESC LIMIT 5
    ''')
    weekly_raw = cur.fetchall()
    weekly_raw.reverse()

    weekly_labels = [row['date'].strftime('%a') for row in weekly_raw] if weekly_raw else ['Mon','Tue','Wed','Thu','Fri']
    weekly_data   = [row['count'] for row in weekly_raw] if weekly_raw else [0]*5

    cur.close()
    conn.close()

    return render_template('dashboard.html',
                           total_students=total_students,
                           pending_count=pending_count,
                           today_present=today_present,
                           attendance_percent=attendance_percent,
                           recent_logs=recent_logs,
                           today_date=datetime.now().strftime('%B %d, %Y'),
                           weekly_labels=json.dumps(weekly_labels),
                           weekly_data=json.dumps(weekly_data))


@app.route('/attendance')
@login_required
def attendance():
    return render_template('attendance.html')


@app.route('/mark_attendance', methods=['POST'])
@login_required
def mark_attendance():
    data = request.json
    if not data or 'image' not in data or 'subject' not in data:
        return jsonify({'status': 'error', 'message': 'Invalid payload'}), 400

    try:
        header, encoded = data['image'].split(",", 1)
        img_data = base64.b64decode(encoded)
        nparr = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        l, a, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        enhanced = cv2.merge((l, a, b_ch))
        enhanced_rgb = cv2.cvtColor(cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR), cv2.COLOR_BGR2RGB)

        face_locations = face_recognition.face_locations(enhanced_rgb, number_of_times_to_upsample=2, model="hog")
        if not face_locations:
            face_locations = face_recognition.face_locations(rgb_img, number_of_times_to_upsample=1, model="hog")
        if not face_locations:
            face_locations = face_recognition.face_locations(rgb_img, number_of_times_to_upsample=2, model="hog")

        if not face_locations:
            return jsonify({'status': 'success', 'results': []})

        encodings = face_recognition.face_encodings(rgb_img, face_locations)

        conn = get_db_connection()
        if not conn:
            return jsonify({'status': 'error', 'message': 'Database error'}), 500

        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT id, roll_number, name, department, face_encoding FROM students WHERE status='approved'")
        students = cur.fetchall()

        known_encodings = [np.array(json.loads(s['face_encoding'])) for s in students]
        known_ids = list(students)

        results: List[Dict[str, Any]] = []
        today_str = datetime.now().strftime('%Y-%m-%d')
        time_str  = datetime.now().strftime('%H:%M:%S')
        subject   = data['subject']

        for face_enc in encodings:
            if not known_encodings:
                results.append({'type': 'unknown'})
                continue

            matches = face_recognition.compare_faces(known_encodings, face_enc, tolerance=0.5)
            distances = face_recognition.face_distance(known_encodings, face_enc)
            best = int(np.argmin(distances))

            if matches[best]:
                matched = known_ids[best]
                sid = matched['id']

                cur.execute("SELECT id FROM attendance WHERE student_id=%s AND date=%s AND subject=%s",
                            (sid, today_str, subject))
                already = cur.fetchone() is not None

                if not already:
                    cur.execute("INSERT INTO attendance (student_id, date, time, subject) VALUES (%s,%s,%s,%s)",
                                (sid, today_str, time_str, subject))
                    conn.commit()

                results.append({'type': 'known', 'id': sid,
                                'name': matched['name'], 'roll_number': matched['roll_number'],
                                'attendance_marked': not already})
            else:
                results.append({'type': 'unknown'})

        cur.close()
        conn.close()
        return jsonify({'status': 'success', 'results': results})

    except Exception as e:
        print(f"Attendance Error: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/pending_students')
@login_required
def pending_students():
    conn = get_db_connection()
    if not conn:
        flash('Database connection error.', 'danger')
        return render_template('pending_students.html', students=[])

    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT id, roll_number, name, department, photo_data, status
        FROM students WHERE status = 'pending'
        ORDER BY id DESC
    """)
    students = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('pending_students.html', students=students)


@app.route('/approve_student/<int:student_id>', methods=['POST'])
@login_required
def approve_student(student_id):
    conn = get_db_connection()
    if not conn:
        flash('Database error.', 'danger')
        return redirect(url_for('pending_students'))

    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT name FROM students WHERE id = %s", (student_id,))
    student = cur.fetchone()
    cur.execute("UPDATE students SET status='approved' WHERE id = %s", (student_id,))
    conn.commit()
    cur.close()
    conn.close()

    if student:
        flash(f" {student['name']} approved! They will now be recognised during attendance.", 'success')
    return redirect(url_for('pending_students'))


@app.route('/reject_student/<int:student_id>', methods=['POST'])
@login_required
def reject_student(student_id):
    conn = get_db_connection()
    if not conn:
        flash('Database error.', 'danger')
        return redirect(url_for('pending_students'))

    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT name FROM students WHERE id = %s", (student_id,))
    student = cur.fetchone()
    cur.execute("DELETE FROM students WHERE id = %s", (student_id,))
    conn.commit()
    cur.close()
    conn.close()

    if student:
        flash(f" {student['name']} rejected and removed from the system.", 'danger')
    return redirect(url_for('pending_students'))


@app.route('/attendance_records')
@login_required
def attendance_records():
    selected_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    try:
        datetime.strptime(selected_date, '%Y-%m-%d')
    except ValueError:
        selected_date = datetime.now().strftime('%Y-%m-%d')

    conn = get_db_connection()
    if not conn:
        flash('Database connection error.', 'danger')
        return render_template('attendance_records.html',
                               records=[], selected_date=selected_date, display_date=selected_date,
                               total_students=0, present_count=0, attendance_percent=0, available_dates=[])

    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute('''
        SELECT s.roll_number, s.name, s.department, a.time, a.subject
        FROM attendance a JOIN students s ON a.student_id = s.id
        WHERE a.date = %s ORDER BY a.time ASC
    ''', (selected_date,))
    records = cur.fetchall()

    cur.execute("SELECT COUNT(*) as count FROM students WHERE status='approved'")
    total_students = cur.fetchone()['count']

    present_count = len(records)
    attendance_percent = int((present_count / total_students) * 100) if total_students > 0 else 0

    cur.execute("SELECT DISTINCT date FROM attendance ORDER BY date DESC")
    available_dates = [row['date'].strftime('%Y-%m-%d') for row in cur.fetchall()]

    cur.close()
    conn.close()

    display_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%B %d, %Y')
    return render_template('attendance_records.html',
                           records=records, selected_date=selected_date, display_date=display_date,
                           total_students=total_students, present_count=present_count,
                           attendance_percent=attendance_percent, available_dates=available_dates)


@app.route('/export_report_by_date')
@login_required
def export_report_by_date():
    selected_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    try:
        datetime.strptime(selected_date, '%Y-%m-%d')
    except ValueError:
        selected_date = datetime.now().strftime('%Y-%m-%d')

    conn = get_db_connection()
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('attendance_records', date=selected_date))

    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('''
        SELECT a.date, a.time, s.roll_number, s.name, s.department, a.subject
        FROM attendance a JOIN students s ON a.student_id = s.id
        WHERE a.date = %s ORDER BY a.time ASC
    ''', (selected_date,))
    data = cur.fetchall()
    cur.close()
    conn.close()

    if not data:
        flash(f'No records found for {selected_date}.', 'warning')
        return redirect(url_for('attendance_records', date=selected_date))

    import pandas as pd
    df = pd.DataFrame(data)
    df.rename(columns={'date':'Date','time':'Time','roll_number':'Roll Number',
                       'name':'Student Name','department':'Department','subject':'Subject'}, inplace=True)
    csv_data = df.to_csv(index=False)
    return Response(csv_data, mimetype="text/csv",
                    headers={"Content-disposition": f"attachment; filename=attendance_{selected_date}.csv"})


@app.route('/export_report')
@login_required
def export_report():
    return redirect(url_for('export_report_by_date', date=datetime.now().strftime('%Y-%m-%d')))


# ─────────────────────────────────────────────
#  403 Handler
# ─────────────────────────────────────────────
@app.errorhandler(403)
def forbidden(e):
    return render_template('login.html'), 403


if __name__ == '__main__':
    app.run(debug=True, port=5000)
