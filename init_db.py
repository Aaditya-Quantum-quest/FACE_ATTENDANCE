import psycopg2
from config import Config
from werkzeug.security import generate_password_hash

def init_database():
    try:
        # First, connect to default 'postgres' database to create the new database if it doesn't exist
        conn_init = psycopg2.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            dbname="postgres"
        )
        conn_init.autocommit = True
        cur_init = conn_init.cursor()
        
        # Check if database exists
        cur_init.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (Config.DB_NAME,))
        exists = cur_init.fetchone()
        
        if not exists:
            print(f"Database '{Config.DB_NAME}' does not exist. Creating...")
            cur_init.execute(f"CREATE DATABASE {Config.DB_NAME}")
            print(f"Database '{Config.DB_NAME}' created successfully.")
        else:
            print(f"Database '{Config.DB_NAME}' already exists.")
            
        cur_init.close()
        conn_init.close()

        # Connect to the target database and run our schemas
        conn = psycopg2.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            dbname=Config.DB_NAME
        )
        cur = conn.cursor()
        
        # Read the SQL file
        with open('db_init.sql', 'r') as f:
            sql_script = f.read()
            
        # Execute the schema script
        cur.execute(sql_script)
        
        # Check if default admin exists
        cur.execute("SELECT * FROM admin WHERE username = %s", ('admin',))
        if not cur.fetchone():
            hashed_pw = generate_password_hash('admin123')
            cur.execute("INSERT INTO admin (username, password_hash) VALUES (%s, %s)", ('admin', hashed_pw))
            print("Default admin created: 'admin' / 'admin123'")
            
        conn.commit()
        cur.close()
        conn.close()
        print("Database tables initialized successfully.")
        
    except Exception as e:
        print(f"Error initializing database: {e}")

if __name__ == '__main__':
    init_database()
