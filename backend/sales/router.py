from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel
from typing import List
from backend.database import get_db_connection
from backend.sales.email_service import send_end_of_day_report
from backend.tenant import get_current_user_context

router = APIRouter(prefix="/sales", tags=["Sales Management"])

class SaleItemSchema(BaseModel):
    product_name: str
    quantity: int
    price: float

class SaleCreateSchema(BaseModel):
    cashier_id: int
    discount: float
    items: List[SaleItemSchema]

def _ensure_sales_tenant(cursor):
    try:
        cursor.execute("ALTER TABLE sales ADD COLUMN tenant_id INT DEFAULT 1;")
    except Exception:
        pass

@router.get("/analytics")
def get_advanced_dashboard_analytics(ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        _ensure_sales_tenant(cursor)
        cursor.execute("SELECT COALESCE(SUM(final_amount), 0.0) as sales_today FROM sales WHERE COALESCE(tenant_id, 1) = %s;", (tid,))
        today_sales = cursor.fetchone()["sales_today"]

        try:
            cursor.execute("SELECT COALESCE(SUM(amount), 0.0) as expenses_total FROM expenses WHERE COALESCE(tenant_id, 1) = %s;", (tid,))
            total_expenses = cursor.fetchone()["expenses_total"]
        except Exception:
            total_expenses = 0.0

        net_profit = max(0.0, today_sales - total_expenses)

        cursor.execute("SELECT COUNT(*) as total_prods FROM products WHERE COALESCE(tenant_id, 1) = %s;", (tid,))
        prod_data = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) as low_stock FROM products WHERE COALESCE(tenant_id, 1) = %s AND stock_quantity <= low_stock_threshold;", (tid,))
        low_stock_data = cursor.fetchone()

        cursor.execute("SELECT id, final_amount, discount, sale_date FROM sales WHERE COALESCE(tenant_id, 1) = %s ORDER BY id DESC LIMIT 10;", (tid,))
        recent_sales = cursor.fetchall()

        cursor.execute("""
            SELECT p.name, SUM(si.quantity) as total_qty, SUM(si.quantity * si.price) as total_revenue
            FROM sale_items si
            JOIN products p ON si.product_id = p.id
            WHERE COALESCE(p.tenant_id, 1) = %s
            GROUP BY si.product_id, p.name
            ORDER BY total_qty DESC LIMIT 5;
        """, (tid,))
        top_prods = cursor.fetchall()

        return {
            "metrics": {
                "today_sales": today_sales,
                "today_profit": net_profit,
                "total_products": prod_data["total_prods"],
                "low_stock_alerts": low_stock_data["low_stock"]
            },
            "recent_transactions": [dict(r) for r in recent_sales],
            "top_products": [dict(r) for r in top_prods]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.post("/checkout")
def process_pos_checkout_transaction(payload: SaleCreateSchema, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        _ensure_sales_tenant(cursor)
        subtotal = sum(item.quantity * item.price for item in payload.items)
        final_amount = max(0.0, subtotal - payload.discount)

        cursor.execute("""
            INSERT INTO sales (tenant_id, cashier_id, discount, final_amount)
            VALUES (%s, %s, %s, %s);
        """, (tid, ctx["user_id"], payload.discount, final_amount))
        sale_id = cursor.lastrowid

        for item in payload.items:
            cursor.execute("SELECT id, stock_quantity FROM products WHERE name = %s AND COALESCE(tenant_id, 1) = %s;", (item.product_name, tid))
            product = cursor.fetchone()
            if not product:
                raise HTTPException(status_code=404, detail=f"Bidhaa '{item.product_name}' haipo ghalani!")
            if product["stock_quantity"] < item.quantity:
                raise HTTPException(status_code=400, detail=f"Mzigo wa '{item.product_name}' hautoshi! Umebaki: {product['stock_quantity']}")

            new_stock = product["stock_quantity"] - item.quantity
            cursor.execute("UPDATE products SET stock_quantity = %s WHERE id = %s;", (new_stock, product["id"]))
            cursor.execute("INSERT INTO sale_items (sale_id, product_id, quantity, price) VALUES (%s, %s, %s, %s);", (sale_id, product["id"], item.quantity, item.price))

        conn.commit()
        return {"success": True, "sale_id": sale_id, "total_paid": final_amount}
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.post("/close-shop")
def close_shop_and_trigger_email_report(username: str, background_tasks: BackgroundTasks, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        cursor.execute("SELECT email FROM users WHERE username = %s;", (username,))
        user_record = cursor.fetchone()
        receiver_email = user_record["email"] if user_record else "inocentcostantino8@gmail.com"

        cursor.execute("SELECT COALESCE(SUM(final_amount), 0.0) as sales_today FROM sales WHERE COALESCE(tenant_id, 1) = %s;", (tid,))
        sales_total = cursor.fetchone()["sales_today"]

        cursor.execute("SELECT COALESCE(SUM(amount), 0.0) as expenses_total FROM expenses WHERE COALESCE(tenant_id, 1) = %s;", (tid,))
        expenses_total = cursor.fetchone()["expenses_total"]

        profit_total = max(0.0, sales_total - expenses_total)

        cursor.execute("SELECT COUNT(*) as low_stock FROM products WHERE COALESCE(tenant_id, 1) = %s AND stock_quantity <= low_stock_threshold;", (tid,))
        low_stock_count = cursor.fetchone()["low_stock"]

        background_tasks.add_task(send_end_of_day_report, sales_total, profit_total, expenses_total, low_stock_count, receiver_email)
        return {"success": True, "message": f"Duka limefungwa rasmi! Angalia ripoti yako: {receiver_email}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()
@router.get("/{sale_id}")
def get_single_sale_receipt(sale_id: int, ctx: dict = Depends(get_current_user_context)):
    """Inavuta undani wa risiti moja pamoja na bidhaa zake zote (kwa Print & WhatsApp)."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        cursor.execute("SELECT id, discount, final_amount, sale_date FROM sales WHERE id = %s AND COALESCE(tenant_id, 1) = %s;", (sale_id, tid))
        sale = cursor.fetchone()
        if not sale:
            raise HTTPException(status_code=404, detail="Risiti haipatikani!")

        cursor.execute("""
            SELECT si.quantity, si.price, COALESCE(p.name, 'Bidhaa Iliyofutwa') as name,
                   COALESCE(p.sku, '-') as sku, COALESCE(p.batch_number, '') as batch, COALESCE(p.expiry_date, '') as expiry
            FROM sale_items si
            LEFT JOIN products p ON si.product_id = p.id
            WHERE si.sale_id = %s;
        """, (sale_id,))
        items = cursor.fetchall()
        subtotal = sum(i["quantity"] * i["price"] for i in items)

        return {
            "sale_id": sale["id"],
            "sale_date": str(sale["sale_date"]),
            "subtotal": subtotal,
            "discount": sale["discount"] or 0.0,
            "total": sale["final_amount"],
            "items": items
        }
    finally:
        cursor.close()
        conn.close()
