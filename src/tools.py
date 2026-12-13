"""
Các công cụ tra cứu dữ liệu JSON cho Helpdesk Agent của Placidusax.

Phạm vi:
- load_json(): đọc tệp JSON trong thư mục data/.
- get_order_status(): tra cứu đơn hàng bằng CẢ order_id và phone.
- check_inventory(): tra cứu biến thể sản phẩm theo mã hàng/tên/màu/size.

Các hàm chỉ đọc dữ liệu, không sửa hoặc tạo đơn hàng.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class DataFileError(Exception):
    """Lỗi khi tệp dữ liệu bị thiếu, hỏng hoặc sai cấu trúc."""


def load_json(filename: str) -> Any:
    """
    Đọc một tệp JSON nằm trực tiếp trong thư mục data/.

    Không cho phép truyền đường dẫn tùy ý (ví dụ ../../secret.txt).
    Hàm phát sinh DataFileError nếu tệp không đọc được hoặc JSON không hợp lệ.
    """
    if not isinstance(filename, str) or not filename.strip():
        raise DataFileError("Tên tệp JSON không hợp lệ.")

    filename = filename.strip()

    if (
        Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
        or not filename.lower().endswith(".json")
    ):
        raise DataFileError("Chỉ được đọc tệp .json nằm trực tiếp trong thư mục data/.")

    path = DATA_DIR / filename

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError as exc:
        raise DataFileError(f"Không tìm thấy tệp dữ liệu: {filename}.") from exc
    except json.JSONDecodeError as exc:
        raise DataFileError(
            f"Tệp {filename} không phải JSON hợp lệ "
            f"(dòng {exc.lineno}, cột {exc.colno})."
        ) from exc
    except UnicodeDecodeError as exc:
        raise DataFileError(f"Tệp {filename} không được mã hóa UTF-8 hợp lệ.") from exc
    except PermissionError as exc:
        raise DataFileError(f"Không có quyền đọc tệp {filename}.") from exc
    except OSError as exc:
        raise DataFileError(f"Không thể đọc tệp {filename}: {exc.__class__.__name__}.") from exc


def _normalize_text(value: str) -> str:
    """Chuẩn hóa chuỗi để so sánh: Unicode NFC, bỏ khoảng trắng thừa, không phân biệt hoa/thường."""
    return " ".join(unicodedata.normalize("NFC", value).strip().casefold().split())


def _normalize_code(value: str) -> str:
    """Mã đơn/mã hàng được so sánh chính xác, không phân biệt hoa/thường."""
    return unicodedata.normalize("NFC", value).strip().upper()


def _normalize_phone(value: str) -> Optional[str]:
    """
    Chuẩn hóa số điện thoại để so sánh.
    Hỗ trợ khoảng trắng, dấu chấm, ngoặc, dấu gạch ngang và đầu +84/84.
    Trả về None nếu đầu vào không hợp lệ.
    """
    if not isinstance(value, str):
        return None

    phone = value.strip()
    if not phone:
        return None

    phone = re.sub(r"[\s().-]", "", phone)

    if phone.startswith("+84"):
        phone = "0" + phone[3:]
    elif phone.startswith("84") and len(phone) in (11, 12, 13, 14, 15):
        phone = "0" + phone[2:]

    if not phone.isdigit() or not 9 <= len(phone) <= 15:
        return None

    return phone


def _require_non_empty_string(record: Dict[str, Any], key: str, context: str) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise DataFileError(f"{context}: trường '{key}' phải là chuỗi không rỗng.")
    return value.strip()


def _validate_orders(raw_data: Any) -> List[Dict[str, Any]]:
    """Kiểm tra cấu trúc và dữ liệu cơ bản của orders.json."""
    if not isinstance(raw_data, list):
        raise DataFileError("orders.json phải chứa một danh sách JSON.")

    seen_order_ids = set()

    for index, order in enumerate(raw_data):
        context = f"Đơn hàng ở vị trí {index}"

        if not isinstance(order, dict):
            raise DataFileError(f"{context} phải là một object JSON.")

        order_id = _require_non_empty_string(order, "order_id", context)
        phone = order.get("phone")
        status = _require_non_empty_string(order, "status", context)

        if _normalize_phone(phone) is None:
            raise DataFileError(f"{context}: trường 'phone' không hợp lệ.")

        normalized_order_id = _normalize_code(order_id)
        if normalized_order_id in seen_order_ids:
            raise DataFileError(f"orders.json có mã đơn bị trùng: {order_id}.")
        seen_order_ids.add(normalized_order_id)

        total = order.get("total")
        if isinstance(total, bool) or not isinstance(total, (int, float)) or total < 0:
            raise DataFileError(f"{context}: trường 'total' phải là số không âm.")

        items = order.get("items", [])
        if not isinstance(items, list):
            raise DataFileError(f"{context}: trường 'items' phải là một danh sách.")

        for item_index, item in enumerate(items):
            item_context = f"{context}, sản phẩm ở vị trí {item_index}"
            if not isinstance(item, dict):
                raise DataFileError(f"{item_context} phải là một object JSON.")

            for key in ("product_code", "product_name", "color", "size"):
                _require_non_empty_string(item, key, item_context)

            quantity = item.get("quantity")
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
                raise DataFileError(f"{item_context}: 'quantity' phải là số nguyên dương.")

        updated_at = order.get("updated_at")
        if updated_at is not None and not isinstance(updated_at, str):
            raise DataFileError(f"{context}: 'updated_at' phải là chuỗi.")

    return raw_data


def _validate_inventory(raw_data: Any) -> List[Dict[str, Any]]:
    """Kiểm tra cấu trúc và dữ liệu cơ bản của inventory.json."""
    if not isinstance(raw_data, list):
        raise DataFileError("inventory.json phải chứa một danh sách JSON.")

    seen_product_codes = set()

    for index, product in enumerate(raw_data):
        context = f"Sản phẩm ở vị trí {index}"

        if not isinstance(product, dict):
            raise DataFileError(f"{context} phải là một object JSON.")

        product_code = _require_non_empty_string(product, "product_code", context)
        _require_non_empty_string(product, "product_name", context)
        _require_non_empty_string(product, "color", context)
        _require_non_empty_string(product, "size", context)

        normalized_code = _normalize_code(product_code)
        if normalized_code in seen_product_codes:
            raise DataFileError(f"inventory.json có product_code bị trùng: {product_code}.")
        seen_product_codes.add(normalized_code)

        stock = product.get("stock")
        if isinstance(stock, bool) or not isinstance(stock, int) or stock < 0:
            raise DataFileError(f"{context}: 'stock' phải là số nguyên không âm.")

        price = product.get("price")
        if price is not None and (
            isinstance(price, bool)
            or not isinstance(price, (int, float))
            or price < 0
        ):
            raise DataFileError(f"{context}: 'price' phải là số không âm hoặc null.")

    return raw_data


def get_order_status(order_id: str, phone: str) -> Dict[str, Any]:
    """
    Tra cứu trạng thái đơn hàng bằng mã đơn và số điện thoại.

    Bắt buộc cả hai thông tin phải khớp. Nếu một trong hai sai, trả về cùng
    một thông báo not_found để không tiết lộ đơn hàng có tồn tại hay không.
    """
    if not isinstance(order_id, str) or not order_id.strip():
        return {
            "status": "invalid_request",
            "message": "Bạn vui lòng cung cấp mã đơn hàng."
        }

    if not isinstance(phone, str) or not phone.strip():
        return {
            "status": "invalid_request",
            "message": "Bạn vui lòng cung cấp số điện thoại đã dùng khi đặt hàng."
        }

    normalized_phone = _normalize_phone(phone)
    if normalized_phone is None:
        return {
            "status": "invalid_request",
            "message": "Số điện thoại chưa đúng định dạng. Bạn vui lòng kiểm tra lại."
        }

    try:
        orders = _validate_orders(load_json("orders.json"))
    except DataFileError as exc:
        return {
            "status": "data_error",
            "message": "Hiện chưa thể tra cứu đơn hàng do dữ liệu gặp sự cố.",
            "detail": str(exc)
        }

    normalized_order_id = _normalize_code(order_id)
    matched_order = None

    for order in orders:
        same_order_id = _normalize_code(order["order_id"]) == normalized_order_id
        same_phone = _normalize_phone(order["phone"]) == normalized_phone

        if same_order_id and same_phone:
            matched_order = order
            break

    if matched_order is None:
        return {
            "status": "not_found",
            "message": (
                "Không tìm thấy thông tin đơn hàng phù hợp. "
                "Bạn vui lòng kiểm tra lại mã đơn và số điện thoại."
            )
        }

    public_items = [
        {
            "product_code": item["product_code"],
            "product_name": item["product_name"],
            "color": item["color"],
            "size": item["size"],
            "quantity": item["quantity"]
        }
        for item in matched_order.get("items", [])
    ]

    return {
        "status": "found",
        "message": "Đã tìm thấy đơn hàng.",
        "data": {
            "order_id": matched_order["order_id"],
            "order_status": matched_order["status"],
            "updated_at": matched_order.get("updated_at"),
            "items": public_items,
            "total": matched_order["total"],
            "currency": matched_order.get("currency", "VND")
        }
    }


def _public_inventory_record(product: Dict[str, Any]) -> Dict[str, Any]:
    """Chọn các trường an toàn, cần thiết để trả kết quả tồn kho."""
    return {
        "product_code": product["product_code"],
        "product_name": product["product_name"],
        "color": product["color"],
        "size": product["size"],
        "stock": product["stock"],
        "in_stock": product["stock"] > 0,
        "price": product.get("price"),
        "currency": product.get("currency", "VND")
    }


def check_inventory(
    product_code: Optional[str] = None,
    product_name: Optional[str] = None,
    color: Optional[str] = None,
    size: Optional[str] = None
) -> Dict[str, Any]:
    """
    Tra cứu tồn kho theo mã hàng, tên sản phẩm, màu sắc và/hoặc kích cỡ.

    Quy tắc:
    - Nếu có product_code: tìm mã hàng chính xác trước; các tiêu chí khác
      (nếu có) được dùng để xác nhận thêm.
    - Nếu không có product_code: lọc theo tất cả tiêu chí được cung cấp.
    - Không có tiêu chí: invalid_request.
    - Nhiều kết quả: ambiguous, yêu cầu khách cung cấp thêm thông tin.
    - Một kết quả có stock = 0: out_of_stock.
    - Một kết quả có stock > 0: found.
    """
    raw_criteria = {
        "product_code": product_code,
        "product_name": product_name,
        "color": color,
        "size": size
    }

    criteria: Dict[str, str] = {}
    for key, value in raw_criteria.items():
        if value is None:
            continue
        if not isinstance(value, str):
            return {
                "status": "invalid_request",
                "message": f"Tiêu chí '{key}' phải là chuỗi."
            }
        cleaned = value.strip()
        if cleaned:
            criteria[key] = cleaned

    if not criteria:
        return {
            "status": "invalid_request",
            "message": (
                "Bạn vui lòng cung cấp ít nhất một thông tin: "
                "mã hàng, tên sản phẩm, màu sắc hoặc kích cỡ."
            )
        }

    try:
        inventory = _validate_inventory(load_json("inventory.json"))
    except DataFileError as exc:
        return {
            "status": "data_error",
            "message": "Hiện chưa thể kiểm tra tồn kho do dữ liệu gặp sự cố.",
            "detail": str(exc)
        }

    if "product_code" in criteria:
        requested_code = _normalize_code(criteria["product_code"])
        candidates = [
            product for product in inventory
            if _normalize_code(product["product_code"]) == requested_code
        ]
    else:
        candidates = inventory

    for key in ("product_name", "color", "size"):
        if key in criteria:
            requested_value = _normalize_text(criteria[key])
            candidates = [
                product for product in candidates
                if _normalize_text(product[key]) == requested_value
            ]

    if not candidates:
        return {
            "status": "not_found",
            "message": (
                "Không tìm thấy sản phẩm phù hợp với thông tin bạn cung cấp. "
                "Bạn vui lòng kiểm tra lại mã hàng, tên, màu sắc hoặc kích cỡ."
            )
        }

    candidates = sorted(candidates, key=lambda item: _normalize_code(item["product_code"]))

    if len(candidates) > 1:
        return {
            "status": "ambiguous",
            "message": (
                "Có nhiều biến thể sản phẩm phù hợp. "
                "Bạn vui lòng cung cấp thêm mã hàng, màu sắc hoặc kích cỡ."
            ),
            "matches": [_public_inventory_record(product) for product in candidates]
        }

    product = candidates[0]
    public_data = _public_inventory_record(product)

    if product["stock"] == 0:
        return {
            "status": "out_of_stock",
            "message": "Sản phẩm đúng mẫu nhưng hiện đã hết hàng.",
            "data": public_data
        }

    return {
        "status": "found",
        "message": "Đã tìm thấy sản phẩm và số lượng tồn kho.",
        "data": public_data
    }
