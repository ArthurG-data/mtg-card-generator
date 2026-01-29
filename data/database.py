from  psycopg2 import connect
import os
from dotenv import load_dotenv

connection = None

def get_connection(conn_string: str):
    global connection
   
    if connection is None:
        connection = connect(conn_string)
    return connection


load_dotenv()
DATABASE_NAME = os.getenv("DATABASE_NAME")
DATABASE_USER = os.getenv("DATABASE_USER")
DATABASE_PASSWORD = os.getenv("DATABASE_PASSWORD")
DATABASE_HOST = os.getenv("DATABASE_HOST")
DATABASE_PORT = os.getenv("DATABASE_PORT")

def get_conn_string():
    conn_string = f"dbname={DATABASE_NAME} user={DATABASE_USER} password={DATABASE_PASSWORD} host={DATABASE_HOST} port={DATABASE_PORT}"
    return conn_string
       