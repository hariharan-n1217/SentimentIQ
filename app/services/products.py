"""
Product management service.
Handles product querying, creation, updating, and deletion with tenant isolation.
"""
import os
import uuid
from typing import Optional, Tuple
from flask import current_app
from werkzeug.datastructures import FileStorage

from app import db
from app.models import Product, Category, Review

ALLOWED_IMAGES = {"png", "jpg", "jpeg", "gif", "webp"}


def list_products(user=None, search: str = "", category_id: Optional[int] = None, page: int = 1, per_page: int = 12):
    """List products with optional search, category filter, and tenant scoping."""
    if user and user.role == "manager":
        query = Product.query.filter_by(created_by=user.id)
    else:
        query = Product.query

    if search:
        query = query.filter(Product.name.ilike(f"%{search}%"))
    if category_id:
        query = query.filter_by(category_id=category_id)

    return query.order_by(Product.created_at.desc()).paginate(page=page, per_page=per_page)


def get_product(product_id: int, user=None) -> Optional[Product]:
    """Retrieve a single product by ID, checking tenant ownership for managers."""
    product = Product.query.get(product_id)
    if not product:
        return None
    if user and user.role == "manager" and product.created_by != user.id:
        return None
    return product


def save_product_image(image_file: FileStorage) -> Optional[str]:
    """Save an uploaded product image file and return the unique filename."""
    if not image_file or not image_file.filename:
        return None
    ext = image_file.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_IMAGES:
        return None
    filename = f"{uuid.uuid4().hex}.{ext}"
    upload_path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
    image_file.save(upload_path)
    return filename


def create_product(
    name: str,
    category_id: int,
    creator_id: int,
    description: str = "",
    brand: str = "",
    price: Optional[float] = None,
    product_url: Optional[str] = None,
    image_file: Optional[FileStorage] = None,
) -> Tuple[Optional[Product], Optional[str]]:
    """Create and persist a new product."""
    if not name or not category_id:
        return None, "Product name and category are required."

    image_filename = save_product_image(image_file) if image_file else None

    product = Product(
        name=name.strip(),
        category_id=category_id,
        created_by=creator_id,
        description=description.strip() if description else None,
        brand=brand.strip() if brand else None,
        price=price,
        product_url=product_url.strip() if product_url else None,
        image_url=image_filename,
    )
    db.session.add(product)
    db.session.commit()
    return product, None


def update_product(
    product: Product,
    name: str,
    category_id: int,
    description: str = "",
    brand: str = "",
    price: Optional[float] = None,
    product_url: Optional[str] = None,
    is_active: bool = True,
    image_file: Optional[FileStorage] = None,
) -> Tuple[Product, Optional[str]]:
    """Update fields of an existing product."""
    product.name = name.strip() if name else product.name
    product.category_id = category_id or product.category_id
    product.description = description.strip() if description else None
    product.brand = brand.strip() if brand else None
    product.price = price
    product.product_url = product_url.strip() if product_url else None
    product.is_active = is_active

    if image_file and image_file.filename:
        new_filename = save_product_image(image_file)
        if new_filename:
            product.image_url = new_filename

    db.session.commit()
    return product, None


def delete_product(product: Product) -> bool:
    """Delete a product from the database."""
    db.session.delete(product)
    db.session.commit()
    return True

