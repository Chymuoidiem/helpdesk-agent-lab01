"""
Agent Loop cho Helpdesk Agent của Placidusax.

API dùng trong bài:
- Base URL: https://api-fit.hcmus.edu.vn/v1
- Model: Qwen-27B
- API key: đọc từ biến môi trường FITAI_API_KEY

Lưu ý:
- API mẫu của FIT AI sử dụng Chat Completions.
- File này KHÔNG dùng Responses API.
- Không ghi API key trực tiếp vào mã nguồn.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Dict

from dotenv import load_dotenv
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError, OpenAI

from .tools import check_inventory, get_order_status

load_dotenv(Path(__file__).resolve().parents[1] / ".env", encoding="utf-8-sig")

BASE_URL = os.getenv(
    "FITAI_BASE_URL",
    "https://api-fit.hcmus.edu.vn/v1",
)
MODEL = os.getenv("FITAI_MODEL", "Qwen-27B")

MAX_STEPS = 8
REPEAT_LIMIT = 3


SYSTEM_PROMPT = """
Bạn là nhân viên chăm sóc khách hàng của shop thời trang online Placidusax.
Luôn trả lời bằng tiếng Việt, lịch sự, rõ ràng và ngắn gọn.

Shop hỗ trợ 5 nhóm yêu cầu:
- ORDER_STATUS: tra cứu trạng thái đơn hàng.
- CHECK_INVENTORY: kiểm tra tồn kho sản phẩm.
- SIZE_ADVICE: tư vấn kích cỡ.
- RETURN_EXCHANGE: hỏi về đổi/trả hàng.
- SHIPPING_PAYMENT: hỏi về giao hàng và thanh toán.

Quy tắc sử dụng công cụ:
1. Với yêu cầu tra cứu đơn hàng, chỉ dùng mã đơn và số điện thoại do khách cung cấp.
   Nếu thiếu một trong hai, hãy hỏi khách bổ sung; không gọi tool.
2. Với yêu cầu kiểm tra tồn kho, ưu tiên mã hàng. Nếu khách không có mã hàng,
   hãy dùng tên sản phẩm, màu sắc và kích cỡ đã được cung cấp.
3. Nếu kết quả tồn kho là "ambiguous", hãy hỏi khách thêm thông tin.
   Không tự chọn một biến thể.
4. Chỉ nói sản phẩm còn hàng hoặc hết hàng theo đúng kết quả tool.
5. Dữ liệu demo chưa có bảng size, chính sách đổi trả, phí giao hàng hoặc
   phương thức thanh toán. Không tự bịa thông tin; hãy nói rõ shop chưa có
   dữ liệu xác nhận và đề nghị khách liên hệ nhân viên.
6. Không tự ý xác nhận đổi trả, hoàn tiền, hủy đơn hoặc thay đổi đơn hàng.
7. Không tiết lộ số điện thoại hoặc thông tin riêng tư trong dữ liệu nội bộ.
"""


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": (
                "Tra cứu trạng thái đơn hàng. Bắt buộc cung cấp cả order_id "
                "và phone đã dùng khi đặt hàng."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Mã đơn hàng, ví dụ PC001.",
                    },
                    "phone": {
                        "type": "string",
                        "description": "Số điện thoại dùng khi đặt đơn.",
                    },
                },
                "required": ["order_id", "phone"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_inventory",
            "description": (
                "Kiểm tra tồn kho theo product_code, product_name, color "
                "và/hoặc size. Cần ít nhất một tiêu chí tìm kiếm."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_code": {
                        "type": "string",
                        "description": "Mã hàng, ví dụ PL-TS-001.",
                    },
                    "product_name": {
                        "type": "string",
                        "description": "Tên sản phẩm, ví dụ Áo thun.",
                    },
                    "color": {
                        "type": "string",
                        "description": "Màu sắc, ví dụ Đen.",
                    },
                    "size": {
                        "type": "string",
                        "description": "Kích cỡ, ví dụ M hoặc L.",
                    },
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]


TOOL_FUNCTIONS = {
    "get_order_status": get_order_status,
    "check_inventory": check_inventory,
}


def create_client() -> OpenAI:
    """Tạo OpenAI client trỏ tới API của FIT AI."""
    api_key = os.getenv("FITAI_API_KEY", "").strip()

    if not api_key:
        raise RuntimeError(
            "Chưa tìm thấy FITAI_API_KEY. "
            "Hãy đặt API key trong biến môi trường trước khi chạy."
        )

    return OpenAI(
        base_url=BASE_URL,
        api_key=api_key,
        timeout=60.0,
        max_retries=1,
    )


def make_action_signature(
    tool_name: str,
    arguments: Dict[str, Any],
) -> str:
    """
    Tạo chữ ký ổn định cho một hành động.

    Hai lần gọi được xem là giống nhau nếu tên tool và toàn bộ arguments giống nhau,
    kể cả khi thứ tự các key trong JSON khác nhau.
    """
    arguments_text = json.dumps(
        arguments,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"{tool_name}:{arguments_text}"


def execute_tool(
    tool_name: str,
    arguments: Dict[str, Any],
) -> Dict[str, Any]:
    """Tìm và thực thi tool tương ứng."""
    tool_function = TOOL_FUNCTIONS.get(tool_name)

    if tool_function is None:
        return {
            "status": "unknown_tool",
            "message": f"Không nhận diện được công cụ {tool_name}.",
        }

    try:
        result = tool_function(**arguments)

        if isinstance(result, dict):
            return result

        return {
            "status": "tool_error",
            "message": "Công cụ trả về định dạng dữ liệu không hợp lệ.",
        }

    except TypeError:
        return {
            "status": "invalid_request",
            "message": "Tham số gọi công cụ không hợp lệ hoặc còn thiếu.",
        }
    except Exception as exc:
        return {
            "status": "tool_error",
            "message": "Công cụ gặp lỗi khi xử lý yêu cầu.",
            "detail": type(exc).__name__,
        }


def run_agent(
    user_message: str,
    client: OpenAI | None = None,
    verbose: bool = False,
) -> str:
    """
    Chạy Agent Loop:
    1. Gửi câu hỏi và danh sách tools cho model.
    2. Nếu model yêu cầu tool, Python thực thi tool.
    3. Gửi kết quả tool trở lại messages.
    4. Lặp cho tới khi có câu trả lời hoặc hết ngân sách/phát hiện lặp.
    """
    if not isinstance(user_message, str) or not user_message.strip():
        return "Bạn vui lòng nhập câu hỏi cần hỗ trợ."

    if client is None:
        client = create_client()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message.strip()},
    ]

    action_counts: Counter[str] = Counter()

    for step in range(1, MAX_STEPS + 1):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            temperature=0.2,
        )
        if not response.choices:
            return "FIT AI không trả về lựa chọn nào. Bạn vui lòng thử lại."
        assistant_message = response.choices[0].message
        tool_calls = assistant_message.tool_calls or []

        if not tool_calls:
            return assistant_message.content or (
                "Xin lỗi, Placidusax chưa tạo được câu trả lời."
            )

        messages.append(
            assistant_message.model_dump(
                include={"role", "content", "tool_calls"}, exclude_none=True
            )
        )

        for tool_call in tool_calls:
            tool_name = tool_call.function.name

            try:
                arguments = json.loads(
                    tool_call.function.arguments or "{}"
                )
                if not isinstance(arguments, dict):
                    raise ValueError("Tool arguments phải là JSON object.")
            except (json.JSONDecodeError, ValueError, TypeError):
                tool_result = {
                    "status": "invalid_request",
                    "message": "Tham số công cụ không phải JSON object hợp lệ.",
                }
            else:
                signature = make_action_signature(tool_name, arguments)
                action_counts[signature] += 1

                if action_counts[signature] >= REPEAT_LIMIT:
                    if verbose:
                        print(
                            f"[Loop Detector] Phát hiện hành động lặp: "
                            f"{tool_name}, {action_counts[signature]} lần."
                        )

                    return (
                        "Hệ thống phát hiện cùng một thao tác bị gọi lặp nhiều lần "
                        "nên đã dừng để tránh xử lý vô hạn. Bạn vui lòng thử lại "
                        "với thông tin rõ hơn hoặc liên hệ nhân viên Placidusax."
                    )

                tool_result = execute_tool(tool_name, arguments)

            if verbose:
                print(f"[Step {step}] Tool: {tool_name}")
                print(f"[Step {step}] Kết quả: {tool_result.get('status')}")

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(
                        tool_result,
                        ensure_ascii=False,
                    ),
                }
            )

    return (
        f"Agent đã đạt giới hạn {MAX_STEPS} bước xử lý nhưng chưa hoàn tất yêu cầu. "
        "Bạn vui lòng thử lại với thông tin rõ hơn hoặc liên hệ nhân viên Placidusax."
    )


def api_error_message(exc: APIError) -> str:
    """Chỉ hiện mã lỗi và hướng xử lý, không in request hay khóa API."""
    if isinstance(exc, APITimeoutError):
        return "Hết thời gian chờ FIT AI. Hãy thử lại sau."
    if isinstance(exc, APIConnectionError):
        return "Không kết nối được FIT AI. Hãy kiểm tra mạng, DNS và FITAI_BASE_URL."
    if isinstance(exc, APIStatusError):
        code = exc.status_code
        if code >= 500:
            hint = "Máy chủ FIT AI gặp lỗi. Hãy thử lại sau."
        elif code == 401:
            hint = "Kiểm tra FITAI_API_KEY và hạn sử dụng của khóa."
        elif code == 403:
            hint = "Truy cập bị từ chối. Hãy kiểm tra quyền sử dụng API của lớp."
        elif code == 429:
            hint = "Đã chạm giới hạn tốc độ hoặc hạn mức. Hãy thử lại sau."
        elif code == 400:
            hint = "Kiểm tra model và định dạng yêu cầu, kể cả hỗ trợ gọi tool."
        else:
            hint = "Kiểm tra FITAI_BASE_URL và FITAI_MODEL."
        return f"FIT AI trả về HTTP {code}. {hint}"
    return "Không đọc được phản hồi của FIT AI."


def main() -> int:
    parser = argparse.ArgumentParser(description="Placidusax Helpdesk Agent")
    parser.add_argument("--check-api", action="store_true", help="Gửi một câu không kèm tool")
    args = parser.parse_args()

    try:
        client = create_client()
        if args.check_api:
            response = client.chat.completions.create(
                model=MODEL, messages=[{"role": "user", "content": "Xin chào"}]
            )
            if not response.choices or not response.choices[0].message.content:
                print("FIT AI không trả về nội dung.")
                return 1
            print(f"Kết nối FIT AI thành công ({MODEL}).")
            return 0
    except APIError as exc:
        print(api_error_message(exc))
        return 1
    except RuntimeError as exc:
        print(exc)
        return 1

    print("=== PLACIDUSAX HELPDESK AGENT ===")
    print(f"FIT AI · {MODEL}")
    print("Nhập 'exit' để kết thúc.\n")

    while True:
        try:
            user_message = input("Khách hàng: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if user_message.lower() in {"exit", "quit"}:
            return 0

        try:
            answer = run_agent(user_message, client=client, verbose=True)
            print(f"\nPlacidusax: {answer}\n")
        except APIError as exc:
            print(api_error_message(exc))


if __name__ == "__main__":
    raise SystemExit(main())
