import os

import pymysql

def get_mysql_connection():
  return pymysql.connect(
    host=os.getenv("MYSQL_HOST", "localhost"),
    user=os.getenv("MYSQL_USER", "root"),
    password=os.getenv("MYSQL_PASSWORD", "1234"),
    database=os.getenv("MYSQL_DB", "enlaces"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    connect_timeout=5,
    cursorclass=pymysql.cursors.DictCursor
  )