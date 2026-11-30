from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from backend.database import get_db_connection
from backend.auth.security import verify_password, get_password_hash, create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication & HR"])

class UserRegisterSchema(BaseModel):
    username: str
    email: str
    password: str
    role_id: int = 3

class PublicSignupSchema(BaseModel):
    username: str
    email: str
    password: str

class UserUpdateSchema(BaseModel):
    username: str
    email: str
    role_id: int

class ResetPasswordSchema(BaseModel):
    email: str
    new_password: str

def _ensure_approval_column(cursor):
    """Inahakikisha safu ya is_approved ipo kwenye jedwali la users."""
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN is_approved TINYINT(1) DEFAULT 1;")
    except Exception:
        pass

# 1. LIVE USER LOGIN ACTION (WITH ADMIN APPROVAL CHECK)
@router.post("/login")
def login_user_endpoint(form_data: OAuth2PasswordRequestForm = Depends()):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_approval_column(cursor)
        cursor.execute("""
            SELECT u.id, u.username, u.email, u.password_hash, u.is_approved, r.name as role_name
            FROM users u
            JOIN roles r ON u.role_id = r.id
            WHERE u.email = %s OR u.username = %s;
        """, (form_data.username, form_data.username))
        
        user = cursor.fetchone()
        if not user:
            raise HTTPException(status_code=400, detail="Barua pepe au jina hili halijasajiliwa!")

        if not verify_password(form_data.password, user["password_hash"]):
            raise HTTPException(status_code=400, detail="Nenosiri uliloingiza sio sahihi!")

        # ULINZI MKALI: Zuia kuingia kama Admin bado hajaidhinisha akaunti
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
            "username": user["username"]
        }
    finally:
        cursor.close()
        conn.close()

# 2. PUBLIC SIGNUP ENDPOINT (INASUBIRI IDHINI YA ADMIN)
@router.post("/signup", status_code=201)
def public_user_signup(payload: PublicSignupSchema):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_approval_column(cursor)
        if len(payload.password) < 6:
            raise HTTPException(status_code=400, detail="Nenosiri lazima liwe na herufi au namba zisizopungua 6!")

        cursor.execute("SELECT id FROM users WHERE username = %s OR email = %s;", (payload.username, payload.email))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Jina au Barua pepe hii tayari imeshasajiliwa!")

        hashed_password = get_password_hash(payload.password)
        # Akaunti mpya inawekwa is_approved = 0 (Pending) na role_id = 3 (Cashier)
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role_id, is_approved)
            VALUES (%s, %s, %s, 3, 0);
        """, (payload.username, payload.email, hashed_password))
        conn.commit()
        return {
            "success": True,
            "message": "Usajili umepokelewa! Subiri Administrator aidhinishe akaunti yako ili uweze kuingia."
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

# 3. ADMIN REGISTER STAFF (MOJA KWA MOJA APPROVED = 1)
@router.post("/register", status_code=201)
def register_new_staff_member(payload: UserRegisterSchema):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_approval_column(cursor)
        cursor.execute("SELECT id FROM users WHERE username = %s OR email = %s;", (payload.username, payload.email))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Mfanyakazi huyu tayari ameshasajiliwa!")
            
        hashed_password = get_password_hash(payload.password)
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role_id, is_approved)
            VALUES (%s, %s, %s, %s, 1);
        """, (payload.username, payload.email, hashed_password, payload.role_id))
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

# 4. ADMIN APPROVE USER ACCOUNT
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

# 5. LIST ALL STAFF ROWS
@router.get("/staff")
def list_all_system_staff():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_approval_column(cursor)
        cursor.execute("""
            SELECT u.id, u.username, u.email, r.name as role_name, u.role_id, COALESCE(u.is_approved, 1) as is_approved
            FROM users u
            JOIN roles r ON u.role_id = r.id
            ORDER BY u.is_approved ASC, u.id ASC;
        """)
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

# 6. UPDATE SYSTEM STAFF RECORD
@router.put("/staff/{user_id}")
def update_staff_member(user_id: int, payload: UserUpdateSchema):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("""
            UPDATE users SET username = %s, email = %s, role_id = %s WHERE id = %s;
        """, (payload.username, payload.email, payload.role_id, user_id))
        conn.commit()
        return {"success": True, "message": "Taarifa za mfanyakazi zimesasishwa!"}
    finally:
        cursor.close()
        conn.close()

# 7. FORGOT PASSWORD ACTION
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

# 8. DELETE SYSTEM STAFF MEMBER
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
