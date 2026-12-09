from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from typing import Optional
from backend.database import get_db_connection
from backend.auth.security import verify_password, get_password_hash, create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication & HR"])

class UserRegisterSchema(BaseModel):
    username: str
    email: str
    password: str
    role_id: int = 3
    business_type: Optional[str] = "Retail & Grocery"
    sale_mode: Optional[str] = "Rejareja"

class PublicSignupSchema(BaseModel):
    username: str
    email: str
    password: str
    business_type: str = "Retail & Grocery"
    sale_mode: str = "Rejareja"

class UserUpdateSchema(BaseModel):
    username: str
    email: str
    role_id: int

class ResetPasswordSchema(BaseModel):
    email: str
    new_password: str

def _ensure_user_columns(cursor):
    """Inaongeza safu mpya kwenye users bila kufuta data zilizopo."""
    alter_queries = [
        "ALTER TABLE users ADD COLUMN is_approved TINYINT(1) DEFAULT 1;",
        "ALTER TABLE users ADD COLUMN business_type VARCHAR(100) DEFAULT 'Retail & Grocery';",
        "ALTER TABLE users ADD COLUMN sale_mode VARCHAR(50) DEFAULT 'Rejareja';"
    ]
    for q in alter_queries:
        try:
            cursor.execute(q)
        except Exception:
            pass

@router.post("/login")
def login_user_endpoint(form_data: OAuth2PasswordRequestForm = Depends()):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_user_columns(cursor)
        cursor.execute("""
            SELECT u.id, u.username, u.email, u.password_hash, u.is_approved, 
                   COALESCE(u.business_type, 'Retail & Grocery') as business_type,
                   COALESCE(u.sale_mode, 'Rejareja') as sale_mode,
                   r.name as role_name
            FROM users u
            JOIN roles r ON u.role_id = r.id
            WHERE u.email = %s OR u.username = %s;
        """, (form_data.username, form_data.username))
        
        user = cursor.fetchone()
        if not user:
            raise HTTPException(status_code=400, detail="Barua pepe au jina hili halijasajiliwa!")

        if not verify_password(form_data.password, user["password_hash"]):
            raise HTTPException(status_code=400, detail="Nenosiri uliloingiza sio sahihi!")

        if user.get("is_approved", 1) == 0 and user["id"] != 1:
            raise HTTPException(
                status_code=403,
                detail="🔒 Akaunti yako bado inasubiri idhini (Confirmation) ya Administrator!"
            )

        access_token = create_access_token(data={"sub": user["email"]})
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "role": user["role_name"],
            "username": user["username"],
            "business_type": user["business_type"],
            "sale_mode": user["sale_mode"]
        }
    finally:
        cursor.close()
        conn.close()

@router.post("/signup", status_code=201)
def public_user_signup(payload: PublicSignupSchema):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_user_columns(cursor)
        if len(payload.password) < 6:
            raise HTTPException(status_code=400, detail="Nenosiri lazima liwe na herufi zisizopungua 6!")

        cursor.execute("SELECT id FROM users WHERE username = %s OR email = %s;", (payload.username, payload.email))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Jina au Barua pepe hii tayari imeshasajiliwa!")

        hashed_password = get_password_hash(payload.password)
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role_id, is_approved, business_type, sale_mode)
            VALUES (%s, %s, %s, 3, 0, %s, %s);
        """, (payload.username, payload.email, hashed_password, payload.business_type, payload.sale_mode))
        conn.commit()
        return {
            "success": True,
            "message": f"Usajili ({payload.business_type} - {payload.sale_mode}) umepokelewa! Subiri idhini ya Administrator."
        }
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.post("/register", status_code=201)
def register_new_staff_member(payload: UserRegisterSchema):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_user_columns(cursor)
        cursor.execute("SELECT id FROM users WHERE username = %s OR email = %s;", (payload.username, payload.email))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Mfanyakazi huyu tayari ameshasajiliwa!")
            
        hashed_password = get_password_hash(payload.password)
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role_id, is_approved, business_type, sale_mode)
            VALUES (%s, %s, %s, %s, 1, %s, %s);
        """, (payload.username, payload.email, hashed_password, payload.role_id, payload.business_type, payload.sale_mode))
        conn.commit()
        return {"success": True, "message": f"Mfanyakazi [{payload.username}] amesajiliwa kikamilifu!"}
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.patch("/staff/{user_id}/approve")
def approve_staff_member(user_id: int):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("UPDATE users SET is_approved = 1 WHERE id = %s;", (user_id,))
        conn.commit()
        return {"success": True, "message": "Akaunti imeidhinishwa kikamilifu!"}
    finally:
        cursor.close()
        conn.close()

@router.get("/staff")
def list_all_system_staff():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_user_columns(cursor)
        cursor.execute("""
            SELECT u.id, u.username, u.email, r.name as role_name, u.role_id, 
                   COALESCE(u.is_approved, 1) as is_approved,
                   COALESCE(u.business_type, 'Retail & Grocery') as business_type,
                   COALESCE(u.sale_mode, 'Rejareja') as sale_mode
            FROM users u
            JOIN roles r ON u.role_id = r.id
            ORDER BY u.is_approved ASC, u.id ASC;
        """)
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

@router.put("/staff/{user_id}")
def update_staff_member(user_id: int, payload: UserUpdateSchema):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("UPDATE users SET username = %s, email = %s, role_id = %s WHERE id = %s;", (payload.username, payload.email, payload.role_id, user_id))
        conn.commit()
        return {"success": True, "message": "Taarifa za mfanyakazi zimesasishwa!"}
    finally:
        cursor.close()
        conn.close()

@router.patch("/reset-password")
def reset_user_password_endpoint(payload: ResetPasswordSchema):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("SELECT id FROM users WHERE email = %s;", (payload.email,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Barua pepe hii haijasajiliwa!")
        new_hash = get_password_hash(payload.new_password)
        cursor.execute("UPDATE users SET password_hash = %s WHERE email = %s;", (new_hash, payload.email))
        conn.commit()
        return {"success": True, "message": "Nenosiri jipya limehifadhiwa!"}
    finally:
        cursor.close()
        conn.close()

@router.delete("/staff/{user_id}")
def delete_staff_member(user_id: int):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        if user_id == 1:
            raise HTTPException(status_code=400, detail="Huwezi kufuta akaunti kuu ya Administrator!")
        cursor.execute("DELETE FROM users WHERE id = %s;", (user_id,))
        conn.commit()
        return {"success": True, "message": "Akaunti imefutwa kikamilifu!"}
    finally:
        cursor.close()
        conn.close()
