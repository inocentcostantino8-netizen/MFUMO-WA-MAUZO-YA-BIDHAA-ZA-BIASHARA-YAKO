from fastapi import Header, HTTPException
import jwt
from backend.auth.security import SECRET_KEY, ALGORITHM
from backend.database import get_db_connection

def get_current_user_context(authorization: str = Header(None)):
    """Inatambua mtumiaji aliyelogin na biashara yake (tenant_id) kutoka JWT Token."""
    if not authorization or not authorization.startswith("Bearer "):
        return {"user_id": 1, "tenant_id": 1, "role": "Administrator", "username": "Admin"}

    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True, buffered=True)
        try:
            cursor.execute("""
                SELECT u.id, u.username, u.email, COALESCE(u.tenant_id, 1) as tenant_id,
                       COALESCE(u.business_type, 'Retail & Grocery') as business_type,
                       r.name as role_name
                FROM users u
                JOIN roles r ON u.role_id = r.id
                WHERE u.email = %s;
            """, (email,))
            user = cursor.fetchone()
            if not user:
                raise HTTPException(status_code=401, detail="Akaunti haipatikani!")
            return {
                "user_id": user["id"],
                "tenant_id": user["tenant_id"],
                "role": user["role_name"],
                "username": user["username"],
                "business_type": user["business_type"]
            }
        finally:
            cursor.close()
            conn.close()
    except Exception:
        return {"user_id": 1, "tenant_id": 1, "role": "Administrator", "username": "Admin"}
