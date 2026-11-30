import os, json, urllib.parse
from typing import List
from dotenv import load_dotenv
import cloudinary
import cloudinary.uploader
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from database import SessionLocal, Product

load_dotenv()

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True,
)

app = FastAPI()
os.makedirs("static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

STAFF_PASSCODE = "radhe123"
WHATSAPP_NO = "919986561600"

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.on_event("startup")
def seed_demo():
    db = SessionLocal()
    if db.query(Product).count() == 0:
        samples = [
            Product(
                sku="RS-SILK-101",
                name="Pure Mysore Silk Royal Maroon Saree",
                category="silk_saree",
                price=14500,
                description="Authentic Mysore silk with rich gold zari border. Unedited daylight capture.",
                images=json.dumps(["https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=800"]),
                stock_count=1,
                in_stock=True
            ),
            Product(
                sku="RS-1G-201",
                name="Antique Lakshmi Temple 1-Gram Haram",
                category="one_gram",
                price=2450,
                description="Micro-gold plated temple haram with matte finish.",
                images=json.dumps(["https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?w=800"]),
                stock_count=3,
                in_stock=True
            ),
            Product(
                sku="RS-SLV-301",
                name="92.5 Pure Silver Peacock Jhumkas",
                category="silver_925",
                price=3200,
                description="Hallmarked 92.5 sterling silver oxidized peacock jhumkas.",
                images=json.dumps(["https://images.unsplash.com/photo-1535632066927-ab7c9ab60908?w=800"]),
                stock_count=2,
                in_stock=True
            ),
        ]
        db.add_all(samples)
        db.commit()
    db.close()

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.get("/api/products")
def list_products(category: str = "all", search: str = "", db: Session = Depends(get_db)):
    q = db.query(Product)
    if category != "all":
        q = q.filter(Product.category == category)
    if search.strip():
        term = f"%{search.strip()}%"
        q = q.filter((Product.sku.ilike(term)) | (Product.name.ilike(term)))
    items = q.order_by(Product.id.desc()).all()
    return [
        {
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "description": p.description,
            "images": json.loads(p.images),
            "stock_count": p.stock_count,
            "in_stock": p.in_stock and p.stock_count > 0,
        }
        for p in items
    ]

@app.post("/api/products/{pid}/whatsapp")
def whatsapp_quote(pid: int, db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.id == pid).first()
    if not p or not p.in_stock or p.stock_count <= 0:
        raise HTTPException(404, "Item sold out")
    msg = (
        f"Namaste Radhe Silks! I'm interested in *{p.name}* (Code: *{p.sku}*).\n"
        f"Quote Price: ₹{p.price:,} (Free All-India Delivery via India Post). Is it still available?"
    )
    return {"url": f"https://wa.me/{WHATSAPP_NO}?text={urllib.parse.quote(msg)}"}

@app.post("/api/admin/upload")
def upload_product(
    sku: str = Form(...),
    name: str = Form(...),
    category: str = Form(...),
    price: int = Form(...),
    stock_count: int = Form(1),
    description: str = Form(...),
    files: List[UploadFile] = File(...),
    x_token: str = Header(""),
    db: Session = Depends(get_db),
):
    if x_token != STAFF_PASSCODE:
        raise HTTPException(401, "Invalid staff passcode")
    if db.query(Product).filter(Product.sku == sku.strip().upper()).first():
        raise HTTPException(400, f"SKU {sku.strip().upper()} already exists in catalogue")
    urls = []
    for f in files:
        try:
            result = cloudinary.uploader.upload(
                f.file,
                folder="radhe_silks",
                public_id=f"{sku.strip().upper()}_{os.path.splitext(f.filename)[0]}",
                overwrite=True,
            )
            urls.append(result["secure_url"])
        except Exception as e:
            raise HTTPException(400, f"Cloudinary error: {str(e)}")
    item = Product(
        sku=sku.strip().upper(),
        name=name.strip(),
        category=category,
        price=price,
        stock_count=max(0, stock_count),
        in_stock=stock_count > 0,
        description=description.strip(),
        images=json.dumps(urls),
    )
    db.add(item)
    db.commit()
    return {"ok": True}

@app.post("/api/admin/sell/{pid}")
def record_sale(pid: int, x_token: str = Header(""), db: Session = Depends(get_db)):
    if x_token != STAFF_PASSCODE:
        raise HTTPException(401, "Invalid staff passcode")
    p = db.query(Product).filter(Product.id == pid).first()
    if not p:
        raise HTTPException(404, "Not found")
    p.stock_count = max(0, p.stock_count - 1)
    p.in_stock = p.stock_count > 0
    db.commit()
    return {"stock_count": p.stock_count, "in_stock": p.in_stock}