import json
import os

DATA_FILE = os.path.join(os.path.dirname(__file__), "products.json")


def load_products() -> list:
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_products(products: list) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False, indent=2)


def add_or_update_product(product: dict) -> None:
    products = load_products()
    for i, p in enumerate(products):
        if p["id"] == product["id"]:
            products[i] = product
            save_products(products)
            return
    products.append(product)
    save_products(products)


def get_product(product_id: str) -> dict | None:
    for p in load_products():
        if p["id"] == product_id:
            return p
    return None


def get_categories() -> list:
    products = load_products()
    return sorted(set(p["category"] for p in products))


def get_products_by_category(category: str) -> list:
    return [p for p in load_products() if p["category"] == category]


def update_file_id(product_id: str, file_id: str) -> None:
    products = load_products()
    for p in products:
        if p["id"] == product_id:
            p["file_id"] = file_id
            break
    save_products(products)
