from pwdlib import PasswordHash
from datetime import datetime, timedelta, timezone
import jwt
from app.core.config import settings
import sqlite3
from pathlib import Path


password_hash = PasswordHash.recommended()

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)

def create_token(username: str, minutes: int = 60) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes= minutes)
    payload = {"sub" : username, "exp" : expires}
    return jwt.encode(payload, settings.jwt_secret, algorithm = "HS256")

def decode_token(token : str) -> str | None:
   
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None

    return payload.get("sub")

def get_connection():
    path = Path(settings.data_dir) /"users.db"
    path.parent.mkdir(parents = True, exist_ok= True)
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "username TEXT PRIMARY KEY, password_hash TEXT NOT NULL)"
    )
    return connection

def create_user(username: str, password_hash: str) -> bool:
    
    connection = get_connection()
    
    try: 
        connection.execute(
            "INSERT INTO users(username, password_hash) VALUES(?,?)",
            (username, password_hash)
        )
        connection.commit()
        return True

    except: 
        return False
    finally:
        connection.close()


def get_password_hash(username: str)-> str | None:
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT password_hash from users where username =?", (username, )
        ).fetchone()

    finally:
        connection.close()

    return row[0] if row else None
