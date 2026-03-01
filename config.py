import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'default_super_secret_key_for_face_recognition')
    
    # PostgreSQL Configuration
    DB_HOST = os.environ.get('DB_HOST', 'localhost')
    DB_PORT = os.environ.get('DB_PORT', '5432')
    DB_NAME = os.environ.get('DB_NAME', 'face_attendance_db')
    DB_USER = os.environ.get('DB_USER', 'postgres')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', 'BILLIE EILISH')
