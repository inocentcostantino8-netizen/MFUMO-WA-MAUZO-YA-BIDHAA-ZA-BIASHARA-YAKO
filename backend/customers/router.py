from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from backend.database import get_db_connection
from backend.tenant import get_current_user_context

router = APIRouter(prefix="/customers", tags=["Customers Management"])

class CustomerCreateSchema(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    debt_amount: float = 0.0

class DebtUpdateSchema(BaseModel):
    debt_amount: float

def _ensure_cust_tenant(cursor):
    try:
        cursor.execute("ALTER TABLE customers ADD COLUMN tenant_id INT DEFAULT 1;")
    except Exception:
        pass

@router.get("")
def list_customers(ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_cust_tenant(cursor)
        cursor.execute("SELECT * FROM customers WHERE COALESCE(tenant_id, 1) = %s ORDER BY id DESC;", (ctx["tenant_id"],))
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

@router.post("", status_code=201)
def create_customer(payload: CustomerCreateSchema, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_cust_tenant(cursor)
        cursor.execute("INSERT INTO customers (tenant_id, name, phone, email, debt_amount) VALUES (%s, %s, %s, %s, %s);",
                       (ctx["tenant_id"], payload.name, payload.phone, payload.email, payload.debt_amount))
        conn.commit()
        return {"success": True, "message": "Mteja amesajiliwa!"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.patch("/{customer_id}/debt")
def update_customer_debt(customer_id: int, payload: DebtUpdateSchema, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("UPDATE customers SET debt_amount = %s WHERE id = %s AND COALESCE(tenant_id, 1) = %s;",
                       (payload.debt_amount, customer_id, ctx["tenant_id"]))
        conn.commit()
        return {"success": True, "message": "Deni limesasishwa!"}
    finally:
        cursor.close()
        conn.close()

@router.delete("/{customer_id}")
def delete_customer(customer_id: int, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("DELETE FROM customers WHERE id = %s AND COALESCE(tenant_id, 1) = %s;", (customer_id, ctx["tenant_id"]))
        conn.commit()
        return {"success": True, "message": "Mteja amefutwa!"}
    finally:
        cursor.close()
        conn.close()
