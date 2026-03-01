"""
create_admin.py — Run this ONCE to create an admin account.
Usage:  py create_admin.py
"""

from werkzeug.security import generate_password_hash
import psycopg2

# ── DB Config (must match config.py) ──────────────────────────
DB_HOST     = "localhost"
DB_PORT     = "5432"
DB_NAME     = "face_attendance_db"
DB_USER     = "postgres"
DB_PASSWORD = "BILLIE EILISH"          # your PostgreSQL password
# ───────────────────────────────────────────────────────────────

def main():
    print("=" * 45)
    print("  FaceSync — Admin Account Creator")
    print("=" * 45)

    username = input("Enter admin username: ").strip()
    if not username:
        print("❌  Username cannot be empty.")
        return

    password = input("Enter admin password: ").strip()
    if len(password) < 6:
        print("❌  Password must be at least 6 characters.")
        return

    confirm = input("Confirm password: ").strip()
    if password != confirm:
        print("❌  Passwords do not match.")
        return

    try:
        conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASSWORD, dbname=DB_NAME
        )
        cur = conn.cursor()

        cur.execute("SELECT id FROM admin WHERE username = %s", (username,))
        if cur.fetchone():
            print(f"❌  Username '{username}' already exists.")
            cur.close()
            conn.close()
            return

        hashed = generate_password_hash(password, method='pbkdf2:sha256')
        cur.execute("INSERT INTO admin (username, password_hash) VALUES (%s, %s)", (username, hashed))
        conn.commit()
        cur.close()
        conn.close()

        print(f"\n✅  Admin '{username}' created successfully!")
        print("   You can now log in at http://127.0.0.1:5000/login")

    except Exception as e:
        print(f"❌  Database error: {e}")


if __name__ == "__main__":
    main()
