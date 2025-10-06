import os
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt, JWTError
from typing import Literal, Optional, TypedDict

JWT_SECRET = os.getenv("JWT_SECRET", "dev_change_me")
JWT_ALG = os.getenv("JWT_ALG", "HS256")

security = HTTPBearer(auto_error=True)

class User(TypedDict):
    sub: str
    role: Literal["user", "admin"]
    exp: Optional[int]

def decode_token(token: str) -> User:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        return {"sub": payload.get("sub", "unknown"), "role": payload.get("role", "user"), "exp": payload.get("exp")}
    except JWTError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from e

def current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> User:
    if not creds or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    return decode_token(creds.credentials)

def admin_required(user: User = Depends(current_user)) -> User:
    if user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return user
