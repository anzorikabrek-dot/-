import re


def parse_caption(text: str) -> dict:
    """
    Разбирает подпись к фото товара в формате:

    Сумка Milano
    Цена: 8900 руб
    Кожаная сумка ручной работы, натуральная кожа
    #сумки

    Возвращает dict: name, price, description, category
    """
    if not text:
        return {
            "name": "Без названия",
            "price": 0,
            "description": "",
            "category": "Разное",
        }

    lines = [line.strip() for line in text.split("\n") if line.strip()]

    # Название — первая строка
    name = lines[0] if lines else "Без названия"

    # Цена — ищем строку с "цена" или просто числом + руб/₽
    price = 0
    price_line_idx = None
    for i, line in enumerate(lines):
        match = re.search(r"(\d[\d\s]*)\s*(руб|₽|р\.)", line, re.IGNORECASE)
        if match or "цена" in line.lower():
            digits = re.sub(r"[^\d]", "", line)
            if digits:
                price = int(digits)
                price_line_idx = i
                break

    # Категория — первый хештег в тексте
    hashtags = re.findall(r"#(\w+)", text)
    category = hashtags[0] if hashtags else "Разное"

    # Описание — всё остальное, кроме названия, строки с ценой и хештегов
    desc_lines = []
    for i, line in enumerate(lines):
        if i == 0:
            continue
        if i == price_line_idx:
            continue
        clean_line = re.sub(r"#\w+", "", line).strip()
        if clean_line:
            desc_lines.append(clean_line)

    description = "\n".join(desc_lines)

    return {
        "name": name,
        "price": price,
        "description": description,
        "category": category,
    }
