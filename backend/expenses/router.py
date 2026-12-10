from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from backend.database import get_db_connection
from backend.tenant import get_current_user_context

router = APIRouter(prefix="/expenses", tags=["Expense Management"])

class ExpenseCreateSchema(BaseModel):
    category: str
    amount: float
    description: str
    recorded_by: str = "Admin"

def _ensure_exp_tenant(cursor):
    try:
        cursor.execute("ALTER TABLE expenses ADD COLUMN tenant_id INT DEFAULT 1;")
    except Exception:
        pass

@router.get("")
def list_expenses(ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_exp_tenant(cursor)
        cursor.execute("SELECT * FROM expenses WHERE COALESCE(tenant_id, 1) = %s ORDER BY id DESC;", (ctx["tenant_id"],))
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

@router.post("", status_code=201)
def create_expense(payload: ExpenseCreateSchema, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        _ensure_exp_tenant(cursor)
        cursor.execute("INSERT INTO expenses (tenant_id, category, amount, description, recorded_by) VALUES (%s, %s, %s, %s, %s);",
                       (ctx["tenant_id"], payload.category, payload.amount, payload.description, payload.recorded_by))
        conn.commit()
        return {"success": True, "message": "Matumizi yamehifadhiwa!"}
    finally:
        cursor.close()
        conn.close()

@router.delete("/{expense_id}")
def delete_expense(expense_id: int, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("DELETE FROM expenses WHERE id = %s AND COALESCE(tenant_id, 1) = %s;", (expense_id, ctx["tenant_id"]))
        conn.commit()
        return {"success": True, "message": "Rekodi imefutwa!"}
    finally:
        cursor.close()
        conn.close()
