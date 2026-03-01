-- PostgreSQL schema creation script for Face Recognition Attendance System

-- Create Admin table
CREATE TABLE IF NOT EXISTS admin (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL
);

-- Create Students table
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    roll_number VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    department VARCHAR(100) NOT NULL,
    face_encoding TEXT NOT NULL -- Store face encoding JSON or array string
);

-- Create Attendance table
CREATE TABLE IF NOT EXISTS attendance (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    time VARCHAR(50) NOT NULL,
    subject VARCHAR(100) NOT NULL,
    UNIQUE(student_id, date, subject) -- Prevent duplicate entries on the same day for a subject
);

-- Insert a default admin for initial login
-- Password is 'admin123' (hashed via werkzeug logic in Python, but let's just insert standard plain text here or handle insertion via Python). 
-- It is better to create a default admin using init_db.py
