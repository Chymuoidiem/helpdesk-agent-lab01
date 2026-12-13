# Placidusax -- Helpdesk Agent

## 1. Giới thiệu doanh nghiệp

**Placidusax** là cửa hàng quần áo trực tuyến giả lập, chuyên kinh doanh
các sản phẩm thời trang thường ngày như áo thun, áo sơ mi, quần jeans,
váy và phụ kiện.

Cửa hàng phục vụ khách hàng thông qua các kênh trực tuyến. Khách hàng có
thể đặt hàng, hỏi thông tin sản phẩm và liên hệ nhân viên hỗ trợ khi
cần.

## 2. Mục tiêu dự án

Xây dựng một **Helpdesk Agent tối thiểu** hỗ trợ trả lời các yêu cầu
thường gặp của khách hàng Placidusax.

Trong phạm vi bài thực hành, Agent sẽ:

-   Tiếp nhận câu hỏi của khách hàng.
-   Phân loại yêu cầu theo `intent`.
-   Trích xuất thông tin liên quan như `order_id` và `phone`.
-   Sử dụng công cụ tra cứu dữ liệu JSON giả lập để kiểm tra đơn hàng
    hoặc tồn kho khi cần.
-   Khi kiểm tra tồn kho, có thể sử dụng mã hàng (ưu tiên khi hỏi agent), tên sản phẩm, màu sắc và kích cỡ để xác
    định đúng mặt hàng.
-   Giới hạn số bước xử lý và phát hiện trường hợp Agent lặp lại thao
    tác.
-   Trả lời khách hàng dựa trên dữ liệu nhận được.

## 3. Các loại yêu cầu khách hàng

Placidusax xác định 5 nhóm yêu cầu thường gặp:

| Nhóm yêu cầu | Intent | Ví dụ |
| --- | --- | --- |
| Tra cứu đơn hàng | `ORDER_STATUS` | Đơn PC001, số điện thoại 0900000001, đang ở đâu? |
| Kiểm tra tồn kho | `CHECK_INVENTORY` | Mã hàng PL-TS-001 còn hàng không? |
| Tư vấn kích cỡ | `SIZE_ADVICE` | Tôi cao 1m60, nặng 50kg thì nên chọn size nào? |
| Đổi hoặc trả hàng | `RETURN_EXCHANGE` | Tôi muốn đổi chiếc quần vừa nhận thì cần làm gì? |
| Giao hàng và thanh toán | `SHIPPING_PAYMENT` | Shop có giao hàng COD không và phí vận chuyển bao nhiêu? |

## 4. Chức năng của Helpdesk Agent

### 4.1. Phân loại ý định

Schema Pydantic `IntentResult` trong `src/schemas.py` định nghĩa ba trường
`intent`, `order_id` và `phone` theo yêu cầu bước 2.

Ở bước 4, agent gửi câu hỏi và danh sách hai công cụ cho LLM. Dựa trên
hướng dẫn trong `SYSTEM_PROMPT`, LLM quyết định trả lời trực tiếp, hỏi
thêm thông tin hoặc chọn công cụ và truyền tham số. Python thực thi
công cụ và gửi kết quả về cho LLM.

### 4.2. Tra cứu đơn hàng

Agent sử dụng công cụ tra cứu đơn hàng từ dữ liệu JSON giả lập. Công cụ
nhận thông tin cần thiết, chẳng hạn mã đơn hàng và số điện thoại, sau đó
trả về kết quả tra cứu.

### 4.3. Kiểm tra tồn kho

Agent sử dụng công cụ kiểm tra tồn kho từ dữ liệu JSON giả lập.

Thông tin tra cứu có thể bao gồm:

-   `product_code`: mã hàng của sản phẩm.
-   `product_name`: tên sản phẩm.
-   `color`: màu sắc.
-   `size`: kích cỡ.

Ưu tiên sử dụng mã hàng để xác định chính xác sản phẩm. Nếu khách hàng
chỉ cung cấp tên, màu sắc hoặc kích cỡ, Agent có thể dùng các thông tin
đó để tìm kiếm. Nếu có nhiều sản phẩm trùng hoặc chưa đủ thông tin để
xác định mặt hàng, Agent cần hỏi lại khách hàng thay vì tự đoán.

Kết quả tra cứu cần thể hiện mặt hàng phù hợp và số lượng tồn kho.

### 4.4. Kiểm soát vòng lặp xử lý

Agent dừng khi model trả lời, khi hết 8 bước hoặc trước lần gọi thứ 3
của cùng một tool với cùng tham số. Thứ tự khóa JSON không ảnh hưởng
đến bộ đếm. Mỗi bước tương ứng với một lượt hỏi model, có thể có
nhiều lệnh gọi tool. SDK được phép thử lại một lần với lỗi tạm thời.

## 5. Phạm vi và giới hạn

-   Dữ liệu đơn hàng và tồn kho là dữ liệu giả lập lưu trong tệp JSON.
-   Mỗi sản phẩm trong dữ liệu tồn kho nên có mã hàng riêng
    (`product_code`), tên sản phẩm, màu sắc, kích cỡ và số
    lượng tồn.
-   Agent chỉ thực hiện tra cứu, không kết nối hệ thống bán hàng thật.
-   Agent không tự ý xác nhận đổi trả, hoàn tiền hoặc thay đổi đơn hàng.
-   Khi thiếu thông tin hoặc không tìm thấy dữ liệu, Agent cần thông báo
    rõ và đề nghị khách hàng cung cấp thêm thông tin hoặc liên hệ nhân
    viên hỗ trợ.

## 6. Chạy trên Windows (PowerShell)

Từ thư mục gốc của dự án, tạo môi trường nếu chưa có rồi cài thư viện.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Dùng API FIT AI

Đặt khóa trong biến môi trường `FITAI_API_KEY` hoặc trong tệp `.env` ở thư mục gốc. Tệp này đã được loại khỏi Git. Hai biến tùy chọn là `FITAI_BASE_URL` (mặc định `https://api-fit.hcmus.edu.vn/v1`) và `FITAI_MODEL` (mặc định `Qwen-27B`).

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.agent --check-api
.\.venv\Scripts\python.exe -X utf8 -m src.agent
```

Lệnh đầu gửi “Xin chào” qua Chat Completions để kiểm tra kết nối cơ bản. Lệnh thứ hai chạy agent có khai báo hai tool. Mỗi câu hỏi là một lượt độc lập. Khi tra đơn, hãy nhập mã đơn và số điện thoại trong cùng câu. Nhập `exit` để thoát.
