import json
import urllib.request
import urllib.parse
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from backend.database import get_db_connection
from backend.tenant import get_current_user_context

router = APIRouter(prefix="/products", tags=["Inventory Management"])

class ProductCreateSchema(BaseModel):
    name: str
    sku: str
    buying_price: float
    selling_price: float
    wholesale_price: Optional[float] = 0.0
    stock_quantity: int
    low_stock_threshold: Optional[int] = 10
    image_url: Optional[str] = ""
    expiry_date: Optional[str] = None
    batch_number: Optional[str] = ""
    category: Optional[str] = "General"

class ProductUpdateSchema(BaseModel):
    name: str
    sku: str
    buying_price: float
    selling_price: float
    wholesale_price: Optional[float] = 0.0
    stock_quantity: int
    low_stock_threshold: Optional[int] = 10
    image_url: Optional[str] = ""
    expiry_date: Optional[str] = None
    batch_number: Optional[str] = ""
    category: Optional[str] = "General"

class StockUpdateSchema(BaseModel):
    quantity_to_add: int

def _ensure_product_columns(cursor):
    alter_queries = [
        "ALTER TABLE products ADD COLUMN tenant_id INT DEFAULT 1;",
        "ALTER TABLE products ADD COLUMN image_url TEXT;",
        "ALTER TABLE products ADD COLUMN expiry_date VARCHAR(30);",
        "ALTER TABLE products ADD COLUMN batch_number VARCHAR(80);",
        "ALTER TABLE products ADD COLUMN wholesale_price REAL DEFAULT 0.0;",
        "ALTER TABLE products ADD COLUMN category VARCHAR(80) DEFAULT 'General';",
        "ALTER TABLE purchase_orders ADD COLUMN tenant_id INT DEFAULT 1;"
    ]
    for q in alter_queries:
        try:
            cursor.execute(q)
        except Exception:
            pass

@router.get("/fetch-online-image")
def fetch_lightweight_online_image(query: str):
    clean_q = urllib.parse.quote(query.strip())
    wiki_url = f"https://wikipedia.org{clean_q}&gsrlimit=4&prop=pageimages&pithumbsize=240&format=json"
    req = urllib.request.Request(wiki_url, headers={"User-Agent": "SmartBiz-Pro/1.0"})
    images = []
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})
            for page in pages.values():
                thumb = page.get("thumbnail", {}).get("source")
                if thumb:
                    images.append(thumb)
    except Exception:
        pass
    return {"query": query, "images": images}

@router.post("", status_code=201)
def register_new_product(payload: ProductCreateSchema, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        _ensure_product_columns(cursor)
        cursor.execute("SELECT id FROM products WHERE sku = %s AND COALESCE(tenant_id, 1) = %s;", (payload.sku, tid))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Nambari hii ya SKU tayari imeshasajiliwa kwenye duka lako!")

        w_price = payload.wholesale_price if payload.wholesale_price and payload.wholesale_price > 0 else payload.selling_price
        cursor.execute("""
            INSERT INTO products (tenant_id, name, sku, buying_price, selling_price, wholesale_price, stock_quantity, low_stock_threshold, image_url, expiry_date, batch_number, category)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """, (
            tid, payload.name, payload.sku, payload.buying_price, payload.selling_price, w_price,
            payload.stock_quantity, payload.low_stock_threshold, payload.image_url or "",
            payload.expiry_date or None, payload.batch_number or "", payload.category or "General"
        ))
        conn.commit()
        return {"success": True, "message": f"Bidhaa [{payload.name}] imesajiliwa kikamilifu!"}
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@router.get("")
def list_inventory_products(search: Optional[str] = None, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        _ensure_product_columns(cursor)
        if search:
            qp = f"%{search}%"
            cursor.execute("SELECT * FROM products WHERE COALESCE(tenant_id, 1) = %s AND (name LIKE %s OR sku LIKE %s OR batch_number LIKE %s) ORDER BY name ASC;", (tid, qp, qp, qp))
        else:
            cursor.execute("SELECT * FROM products WHERE COALESCE(tenant_id, 1) = %s ORDER BY name ASC;", (tid,))
        
        rows = cursor.fetchall()
        for prod in rows:
            if prod["stock_quantity"] <= prod["low_stock_threshold"]:
                cursor.execute("SELECT id FROM purchase_orders WHERE product_id = %s AND COALESCE(tenant_id, 1) = %s AND status = 'Inasubiri Kuidhinishwa';", (prod["id"], tid))
                if not cursor.fetchone():
                    qty_to_order = max(50, (prod["low_stock_threshold"] * 3) - prod["stock_quantity"])
                    cost = qty_to_order * prod["buying_price"]
                    cursor.execute("INSERT INTO purchase_orders (tenant_id, product_id, quantity_to_order, estimated_cost) VALUES (%s, %s, %s, %s);", (tid, prod["id"], qty_to_order, cost))
        conn.commit()
        return rows
    finally:
        cursor.close()
        conn.close()

@router.patch("/{product_id}/add-stock")
def add_existing_product_stock(product_id: int, payload: StockUpdateSchema, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        cursor.execute("SELECT id, name, stock_quantity FROM products WHERE id = %s AND COALESCE(tenant_id, 1) = %s;", (product_id, tid))
        product = cursor.fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="Bidhaa haipatikani!")
        new_stock = product["stock_quantity"] + payload.quantity_to_add
        cursor.execute("UPDATE products SET stock_quantity = %s WHERE id = %s;", (new_stock, product_id))
        cursor.execute("UPDATE purchase_orders SET status = 'Imekamilika' WHERE product_id = %s AND status = 'Inasubiri Kuidhinishwa';", (product_id,))
        conn.commit()
        return {"success": True, "message": f"Stoki ya {product['name']} imesasishwa!"}
    finally:
        cursor.close()
        conn.close()

@router.put("/{product_id}")
def update_existing_product(product_id: int, payload: ProductUpdateSchema, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        _ensure_product_columns(cursor)
        cursor.execute("SELECT id FROM products WHERE id = %s AND COALESCE(tenant_id, 1) = %s;", (product_id, tid))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Bidhaa haipatikani!")
        w_price = payload.wholesale_price if payload.wholesale_price and payload.wholesale_price > 0 else payload.selling_price
        cursor.execute("""
            UPDATE products 
            SET name = %s, sku = %s, buying_price = %s, selling_price = %s, wholesale_price = %s,
                stock_quantity = %s, low_stock_threshold = %s, image_url = %s, expiry_date = %s, batch_number = %s
            WHERE id = %s AND COALESCE(tenant_id, 1) = %s;
        """, (
            payload.name, payload.sku, payload.buying_price, payload.selling_price, w_price,
            payload.stock_quantity, payload.low_stock_threshold, payload.image_url or "",
            payload.expiry_date or None, payload.batch_number or "", product_id, tid
        ))
        conn.commit()
        return {"success": True, "message": f"Taarifa za [{payload.name}] zimesasishwa!"}
    finally:
        cursor.close()
        conn.close()

@router.delete("/{product_id}")
def delete_existing_product(product_id: int, ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        cursor.execute("DELETE FROM products WHERE id = %s AND COALESCE(tenant_id, 1) = %s;", (product_id, tid))
        conn.commit()
        return {"success": True, "message": "Bidhaa imefutwa ghalani!"}
    finally:
        cursor.close()
        conn.close()

@router.get("/automated-orders")
def get_automated_purchase_orders(ctx: dict = Depends(get_current_user_context)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)
    tid = ctx["tenant_id"]
    try:
        cursor.execute("""
            SELECT po.id, p.name as product_name, p.sku, po.quantity_to_order as quantity, po.estimated_cost as cost, po.status
            FROM purchase_orders po
            JOIN products p ON po.product_id = p.id
            WHERE po.status = 'Inasubiri Kuidhinishwa' AND COALESCE(p.tenant_id, 1) = %s
            ORDER BY po.id DESC;
        """, (tid,))
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()
