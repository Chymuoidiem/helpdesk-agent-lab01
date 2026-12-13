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

  --------------------------------------------------------------------------
  STT               Loại yêu cầu      Intent dự kiến       Ví dụ câu hỏi
  ----------------- ----------------- -------------------- -----------------
  1                 Tra cứu đơn hàng  `ORDER_STATUS`       "Đơn hàng PC001
                                                           của tôi đang ở
                                                           trạng thái nào?"

  2                 Kiểm tra tồn kho  `CHECK_INVENTORY`    "Mã hàng
                                                           PL-TS-001, áo
                                                           thun đen size M
                                                           còn hàng không?"

  3                 Tư vấn kích cỡ    `SIZE_ADVICE`        "Tôi cao 1m60,
                                                           nặng 50kg thì nên
                                                           chọn size nào?"

  4                 Đổi hoặc trả hàng `RETURN_EXCHANGE`    "Tôi muốn đổi
                                                           chiếc quần vừa
                                                           nhận thì cần làm
                                                           gì?"

  5                 Hỏi về giao hàng  `SHIPPING_PAYMENT`   "Shop có giao
                    và thanh toán                          hàng COD không và
                                                           phí vận chuyển
                                                           bao nhiêu?"
  --------------------------------------------------------------------------

## 4. Chức năng dự kiến của Helpdesk Agent

### 4.1. Phân loại ý định

Agent xác định nhóm yêu cầu của khách hàng và trích xuất các trường
thông tin cần thiết:

-   `intent`: loại yêu cầu.
-   `order_id`: mã đơn hàng nếu khách hàng cung cấp.
-   `phone`: số điện thoại nếu khách hàng cung cấp.

Cấu trúc dữ liệu sẽ được định nghĩa bằng Pydantic ở phần triển khai tiếp
theo.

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

Agent có ngân sách số bước xử lý tối đa. Hệ thống cũng cần phát hiện khi
Agent lặp lại cùng một thao tác để tránh xử lý vô hạn.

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
------------------------------------------------------------------------
