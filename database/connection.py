# database/connection.py

import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()  # Read the .env file

def get_db_connection():
    """
    Creates and returns a connection to the PostgreSQL database.
    Call this function whenever you need to talk to the database.
    """
    try:
        conn = psycopg2.connect(
            host=os.getenv('DB_HOST'),
            port=os.getenv('DB_PORT'),
            dbname=os.getenv('DB_NAME'),
            user=os.getenv('DB_USER'),
            password=os.getenv('DB_PASSWORD')
        )
        return conn
    except Exception as e:
        print(f"Database connection failed: {e}")
        return None