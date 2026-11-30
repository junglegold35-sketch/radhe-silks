from sqlalchemy import create_engine, Column, Integer, String, Boolean, Text
from sqlalchemy.orm import sessionmaker, declarative_base

engine = create_engine("sqlite:///./radhe.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String, unique=True, index=True)
    name = Column(String)
    category = Column(String)
    price = Column(Integer)
    description = Column(Text)
    images = Column(Text)  # JSON list of image URLs
    stock_count = Column(Integer, default=1)
    in_stock = Column(Boolean, default=True)

Base.metadata.create_all(bind=engine)