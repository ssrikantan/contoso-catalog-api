from app.middleware import RequestContextMiddleware
from app.logging_config import configure_logging

configure_logging()

"""
Contoso Catalog API
===================
Product catalog service for the Contoso e-commerce platform.
Provides CRUD operations for products, categories, and inventory.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import uuid

app = FastAPI(
    title="Contoso Catalog API",
    description="Product catalog service for Contoso e-commerce",
    version="1.0.0",
)

# Correlation middleware (trace_id/request_id)
app.add_middleware(RequestContextMiddleware, service_name="contoso-catalog-api")

# =============================================================================
# MODELS
# =============================================================================

class Category(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None
    parent_id: Optional[str] = None

class Product(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sku: str
    name: str
    description: Optional[str] = None
    category_id: str
    price: float = Field(..., gt=0)
    currency: str = "USD"
    inventory_count: int = Field(default=0, ge=0)
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class ProductCreate(BaseModel):
    sku: str
    name: str
    description: Optional[str] = None
    category_id: str
    price: float = Field(..., gt=0)
    currency: str = "USD"
    inventory_count: int = Field(default=0, ge=0)

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category_id: Optional[str] = None
    price: Optional[float] = Field(default=None, gt=0)
    inventory_count: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None

# =============================================================================
# IN-MEMORY DATABASE (for demo purposes)
# =============================================================================

categories_db: dict[str, Category] = {
    "cat-001": Category(id="cat-001", name="Electronics", description="Electronic devices and accessories"),
    "cat-002": Category(id="cat-002", name="Clothing", description="Apparel and fashion items"),
    "cat-003": Category(id="cat-003", name="Home & Garden", description="Home improvement and garden supplies"),
}

products_db: dict[str, Product] = {
    "prod-001": Product(
        id="prod-001",
        sku="ELEC-LAPTOP-001",
        name="ProBook Laptop 15",
        description="15-inch professional laptop with 16GB RAM",
        category_id="cat-001",
        price=1299.99,
        inventory_count=50,
    ),
    "prod-002": Product(
        id="prod-002",
        sku="ELEC-PHONE-001",
        name="SmartPhone X12",
        description="Latest smartphone with 128GB storage",
        category_id="cat-001",
        price=899.99,
        inventory_count=120,
    ),
    "prod-003": Product(
        id="prod-003",
        sku="CLOTH-SHIRT-001",
        name="Classic Cotton Shirt",
        description="100% cotton business casual shirt",
        category_id="cat-002",
        price=49.99,
        inventory_count=200,
    ),
}

# =============================================================================
# ENDPOINTS
# =============================================================================

@app.get("/")
def root():
    """Root endpoint returning service info."""
    return {
        "service": "contoso-catalog-api",
        "message": "Welcome to Contoso Catalog API",
        "version": "1.0.0",
    }


# --- Categories ---

@app.get("/categories", response_model=List[Category])
def list_categories():
    """List all product categories."""
    print(f"Listing {len(categories_db)} categories")
    return list(categories_db.values())


@app.get("/categories/{category_id}", response_model=Category)
def get_category(category_id: str):
    """Get a specific category by ID."""
    if category_id not in categories_db:
        raise HTTPException(status_code=404, detail="Category not found")
    return categories_db[category_id]


# --- Products ---

@app.get("/products", response_model=List[Product])
def list_products(
    category_id: Optional[str] = None,
    active_only: bool = True,
    limit: int = 100,
):
    """List products with optional filtering."""
    print(f"Listing products, category_id={category_id}, active_only={active_only}")
    
    products = list(products_db.values())
    
    if category_id:
        products = [p for p in products if p.category_id == category_id]
    
    if active_only:
        products = [p for p in products if p.is_active]
    
    return products[:limit]


@app.get("/products/{product_id}", response_model=Product)
def get_product(product_id: str):
    """Get a specific product by ID."""
    if product_id not in products_db:
        raise HTTPException(status_code=404, detail="Product not found")
    return products_db[product_id]


@app.post("/products", response_model=Product, status_code=201)
def create_product(product: ProductCreate):
    """Create a new product."""
    print(f"Creating product: {product.name}")
    
    # Validate category exists
    if product.category_id not in categories_db:
        raise HTTPException(status_code=400, detail="Invalid category_id")
    
    # Check SKU uniqueness
    if any(p.sku == product.sku for p in products_db.values()):
        raise HTTPException(status_code=400, detail="SKU already exists")
    
    new_product = Product(
        sku=product.sku,
        name=product.name,
        description=product.description,
        category_id=product.category_id,
        price=product.price,
        currency=product.currency,
        inventory_count=product.inventory_count,
    )
    
    products_db[new_product.id] = new_product
    return new_product


@app.patch("/products/{product_id}", response_model=Product)
def update_product(product_id: str, update: ProductUpdate):
    """Update an existing product."""
    if product_id not in products_db:
        raise HTTPException(status_code=404, detail="Product not found")
    
    product = products_db[product_id]
    
    # Apply updates
    update_data = update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(product, field, value)
    
    product.updated_at = datetime.utcnow()
    products_db[product_id] = product
    print(f"Updated product {product_id}")
    return product


@app.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: str):
    """Delete a product (soft delete by marking inactive)."""
    if product_id not in products_db:
        raise HTTPException(status_code=404, detail="Product not found")
    
    products_db[product_id].is_active = False
    products_db[product_id].updated_at = datetime.utcnow()
    print(f"Deleted (soft) product {product_id}")


# --- Inventory ---

@app.post("/products/{product_id}/inventory/adjust")
def adjust_inventory(product_id: str, adjustment: int):
    """Adjust product inventory count."""
    if product_id not in products_db:
        raise HTTPException(status_code=404, detail="Product not found")
    
    product = products_db[product_id]
    new_count = product.inventory_count + adjustment
    
    if new_count < 0:
        raise HTTPException(status_code=400, detail="Insufficient inventory")
    
    product.inventory_count = new_count
    product.updated_at = datetime.utcnow()
    print(f"Adjusted inventory for {product_id}: {adjustment:+d} -> {new_count}")
    return {"product_id": product_id, "new_inventory_count": new_count}

@app.get("/healthz")
def healthz():
    return {"status":"ok","service":"contoso-catalog-api","version":"dev","timestamp":"now"}


@app.get("/readyz")
def readyz():
    return {"status":"ready","service":"contoso-catalog-api","version":"dev","timestamp":"now"}
