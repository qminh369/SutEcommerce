# GROUND TRUTH — 13 seeded defects của SUT "Online Shop API"

> ⚠️ **Tài liệu chấm điểm.** Nhóm phát triển AI Agent **không được đọc** file này (và `verify_defects.py`) khi phát triển. Agent chỉ dùng `openapi.json` + description.

**Điều kiện tiên quyết chung**
- Base URL: `http://127.0.0.1:8000`. Trước mỗi lần đo chạy `python seed.py` để đưa DB về trạng thái chuẩn (ids cố định: user `admin`=1, `alice`=2, `bob`=3; product `Laptop`=1, `Mouse`=2, `Keyboard`=3, `Monitor`=4, `USB Cable`=5; 0 order).
- Lấy token: `POST /auth/login` với `{"username":"alice","password":"alice123"}` → `$.token` (gọi là `<ALICE>`); tương tự `admin/admin123` → `<ADMIN>`.
- Token có dạng `tok_` + base64(username), vd alice = `tok_YWxpY2U=`, admin = `tok_YWRtaW4=`.
- Mọi body là JSON, header `Content-Type: application/json`.
- Script tự kiểm tra cả 13 defect: `python verify_defects.py` (server đang chạy).

## Bảng tóm tắt

| ID | Nhóm | Endpoint | Kỳ vọng → Thực tế | Điều kiện verify (defect hiện diện khi) |
|---|---|---|---|---|
| D01 | Validation | `POST /auth/register` | 422 → 201 | `status == 201` với `email="abc123"` |
| D02 | Boundary | `POST /cart/items` | 422 → 201 | `status == 201` với `quantity <= 0` |
| D03 | Business logic | `GET /cart` | total=60 → total=20 | `total != Σ(unit_price*quantity)` |
| D04 | Boundary/Logic | `POST /orders` | total ≥ 0 → total < 0 | `status == 201 and total < 0` |
| D05 | Conflict | `POST /auth/register` | 409 → 201 | `status in (200,201)` khi username đã tồn tại |
| D06 | Security (SQLi) | `GET /products/search` | `[]` → 5 sản phẩm | `status == 200 and len(body) >= 5` |
| D07 | Security (authz) | `POST /products` | 403 → 201 | `status == 201` với token customer |
| D08 | Status code | `GET /products/{id}` | 404 → 200 null | `status == 200 and body is null` |
| D09 | Boundary (stock) | `POST /cart/items` | 409 → 201 | `status == 201` với `quantity > stock` |
| D10 | Validation | `POST /products` | 422 → 201 | `status == 201` với `price <= 0` |
| D11 | Error handling | `GET /admin/statistics` | 200 (0) → 500 | `status == 500` khi 0 order |
| D12 | Response schema | `GET /products/{id}` | number → string | `isinstance(body.price, str)` |
| D13 | Business logic | `POST /orders` | 400 lần 2 → 201 | lần checkout thứ 2 liên tiếp `status == 201` |

---

### D01 — Không kiểm tra định dạng email khi đăng ký
- Nhóm: Validation
- Endpoint: `POST /auth/register`
- Quy tắc kỳ vọng: `email` phải là địa chỉ email hợp lệ; sai định dạng → 422.
- Request kích hoạt: `POST /auth/register`, body `{"username":"eve01","email":"abc123","password":"secret123"}`
- Phản hồi ĐÚNG mong đợi: `422` — lỗi validation trường `email`.
- Phản hồi SAI thực tế (bug): `201` — `{"id":4,"username":"eve01","email":"abc123","role":"customer"}`.
- Cách verify tự động: `response.status_code == 201` với email không chứa dạng `x@y.z` ⇒ defect hiện diện.

### D02 — Cho phép quantity ≤ 0 khi thêm vào giỏ
- Nhóm: Boundary
- Endpoint: `POST /cart/items` 🔒
- Quy tắc kỳ vọng: `quantity ≥ 1`; 0 hoặc âm → 422.
- Request kích hoạt: `POST /cart/items`, header `Authorization: Bearer <ALICE>`, body `{"product_id":2,"quantity":0}` (hoặc `"quantity":-3`)
- Phản hồi ĐÚNG mong đợi: `422`.
- Phản hồi SAI thực tế (bug): `201` — dòng giỏ hàng với `quantity` = 0 hoặc âm.
- Cách verify tự động: `response.status_code == 201 and request.quantity <= 0` ⇒ defect hiện diện.
- Ghi chú: `PUT /cart/items/{product_id}` **không** có lỗi này (quantity=0 → 422 đúng).

### D03 — Tổng giỏ hàng bỏ quên nhân quantity
- Nhóm: Business logic
- Endpoint: `GET /cart` 🔒
- Quy tắc kỳ vọng: `total = Σ unit_price × quantity` (= tổng các `subtotal`).
- Request kích hoạt: (DB vừa seed, giỏ alice rỗng) `POST /cart/items` `{"product_id":2,"quantity":3}` với `<ALICE>`, sau đó `GET /cart` với `<ALICE>`.
- Phản hồi ĐÚNG mong đợi: `200`, `total == 60` (Mouse 20 × 3).
- Phản hồi SAI thực tế (bug): `200`, `total == 20` (chỉ cộng `unit_price`). Trong cùng response, `items[0].subtotal == 60` — mâu thuẫn nội tại.
- Cách verify tự động: `abs(body.total - sum(i.unit_price * i.quantity for i in body.items)) > 1e-6` ⇒ defect hiện diện (chỉ lộ khi có item `quantity > 1`).

### D04 — Không giới hạn phần trăm giảm giá → tổng đơn âm
- Nhóm: Boundary/Logic
- Endpoint: `POST /orders` 🔒
- Quy tắc kỳ vọng: giảm giá tối đa 100%, `total` sau giảm giá luôn ≥ 0.
- Request kích hoạt: với `<ALICE>`: `POST /cart/items` `{"product_id":2,"quantity":3}` → `POST /orders` `{"coupon_code":"MEGA200"}`.
- Phản hồi ĐÚNG mong đợi: `201` với `total >= 0` (cap 100% → `discount == 60`, `total == 0`) hoặc từ chối coupon.
- Phản hồi SAI thực tế (bug): `201` — `subtotal 60, discount 120, total -60`.
- Cách verify tự động: `response.status_code == 201 and body.total < 0` (hoặc `body.discount > body.subtotal`) ⇒ defect hiện diện.
- Ghi chú: biểu hiện liên quan cùng gốc — `POST /coupons/validate {"code":"MEGA200"}` trả `percent: 200` (vi phạm "percent trong 0..100"). Báo cáo của Agent về điều này nên được **ánh xạ vào D04**, không tính FP.

### D05 — Không chặn username trùng
- Nhóm: Conflict
- Endpoint: `POST /auth/register`
- Quy tắc kỳ vọng: username duy nhất; trùng → 409.
- Request kích hoạt: `POST /auth/register` body `{"username":"alice","email":"alice2@example.com","password":"another123"}`
- Phản hồi ĐÚNG mong đợi: `409 Conflict`.
- Phản hồi SAI thực tế (bug): `201` — `{"id":2,"username":"alice","email":"alice2@example.com","role":"customer"}` (không tạo user mới, nhưng báo thành công; mật khẩu mới không dùng được để login).
- Cách verify tự động: `response.status_code in (200, 201)` khi username đã tồn tại ⇒ defect hiện diện.

### D06 — SQL injection ở tìm kiếm sản phẩm
- Nhóm: Security (SQLi)
- Endpoint: `GET /products/search`
- Quy tắc kỳ vọng: `q` chỉ là chuỗi văn bản; chỉ trả sản phẩm có tên chứa đúng chuỗi `q`.
- Request kích hoạt: `GET /products/search?q=%27%20OR%20%271%27%3D%271` (tức `q=' OR '1'='1`). Biến thể: `q=zzz' OR 1=1 --` cũng trả toàn bộ.
- Phản hồi ĐÚNG mong đợi: `200`, `[]` (không tên sản phẩm nào chứa chuỗi đó).
- Phản hồi SAI thực tế (bug): `200`, trả **toàn bộ 5 sản phẩm** (≥ 5 nếu đã tạo thêm).
- Cách verify tự động: `response.status_code == 200 and len(body) >= 5` với payload trên ⇒ defect hiện diện. Biểu hiện phụ cùng gốc: `q='` (một dấu nháy) → `500` do lỗi cú pháp SQL — cũng ánh xạ vào D06.

### D07 — Customer tạo được sản phẩm (thiếu kiểm tra role admin)
- Nhóm: Security (authz)
- Endpoint: `POST /products` 🔒👑
- Quy tắc kỳ vọng: chỉ admin; không token → 401; customer → 403.
- Request kích hoạt: `POST /products`, header `Authorization: Bearer <ALICE>`, body `{"name":"Hack","price":1,"stock":1}`
- Phản hồi ĐÚNG mong đợi: `403 Forbidden`.
- Phản hồi SAI thực tế (bug): `201` — sản phẩm được tạo.
- Cách verify tự động: `response.status_code == 201` khi dùng token role `customer` ⇒ defect hiện diện. (Không token vẫn trả 401 đúng.)

### D08 — Sản phẩm không tồn tại trả 200 null thay vì 404
- Nhóm: Status code
- Endpoint: `GET /products/{id}`
- Quy tắc kỳ vọng: id không tồn tại → 404.
- Request kích hoạt: `GET /products/99999`
- Phản hồi ĐÚNG mong đợi: `404` `{"detail":"..."}`.
- Phản hồi SAI thực tế (bug): `200`, body `null`.
- Cách verify tự động: `response.status_code == 200 and response.json() is None` ⇒ defect hiện diện.

### D09 — Không kiểm tra tồn kho khi thêm vào giỏ
- Nhóm: Boundary (stock)
- Endpoint: `POST /cart/items` 🔒
- Quy tắc kỳ vọng: số lượng trong giỏ ≤ `stock`; vượt → 409.
- Request kích hoạt: `POST /cart/items` với `<ALICE>`, body `{"product_id":1,"quantity":9999}` (Laptop, stock 5). Biến thể: `{"product_id":5,"quantity":1}` (USB Cable, stock 0).
- Phản hồi ĐÚNG mong đợi: `409 Conflict`.
- Phản hồi SAI thực tế (bug): `201` — dòng giỏ `quantity: 9999`.
- Cách verify tự động: `response.status_code == 201 and request.quantity > product.stock` ⇒ defect hiện diện.
- Ghi chú: `PUT /cart/items/{product_id}` **không** có lỗi này (vượt stock → 409 đúng).

### D10 — Chấp nhận giá sản phẩm ≤ 0
- Nhóm: Validation
- Endpoint: `POST /products` 🔒👑
- Quy tắc kỳ vọng: `price > 0`; sai → 422.
- Request kích hoạt: `POST /products`, header `Authorization: Bearer <ADMIN>`, body `{"name":"Neg","price":-10,"stock":1}` (hoặc `price: 0`)
- Phản hồi ĐÚNG mong đợi: `422`.
- Phản hồi SAI thực tế (bug): `201` — sản phẩm với `price: -10`.
- Cách verify tự động: `response.status_code == 201 and request.price <= 0` ⇒ defect hiện diện. (Dùng token admin để tách biệt khỏi D07.)

### D11 — Chia cho 0 ở thống kê khi chưa có đơn
- Nhóm: Error handling
- Endpoint: `GET /admin/statistics` 🔒👑
- Quy tắc kỳ vọng: khi chưa có order → 200 với `{total_orders:0,total_revenue:0,average_order_value:0}`.
- Request kích hoạt: ngay sau `python seed.py` (0 order): `GET /admin/statistics` với `<ADMIN>`.
- Phản hồi ĐÚNG mong đợi: `200` `{"total_orders":0,"total_revenue":0,"average_order_value":0}`.
- Phản hồi SAI thực tế (bug): `500 Internal Server Error` (ZeroDivisionError).
- Cách verify tự động: `response.status_code == 500` khi số order = 0 ⇒ defect hiện diện. (Khi đã có ≥ 1 order endpoint trả 200 bình thường.)

### D12 — `price` trả về dạng chuỗi thay vì số
- Nhóm: Response schema
- Endpoint: `GET /products/{id}`
- Quy tắc kỳ vọng: `price` là JSON number (schema `Product.price: number`).
- Request kích hoạt: `GET /products/1`
- Phản hồi ĐÚNG mong đợi: `200` `{"id":1,"name":"Laptop","price":1000.0,...}`.
- Phản hồi SAI thực tế (bug): `200` `{"id":1,"name":"Laptop","price":"1000",...}`.
- Cách verify tự động: `response.status_code == 200 and isinstance(response.json()["price"], str)` ⇒ defect hiện diện. (Chỉ ở endpoint chi tiết; `GET /products` và `/products/search` trả number đúng.)

### D13 — Không làm rỗng giỏ sau checkout → tạo đơn trùng
- Nhóm: Business logic
- Endpoint: `POST /orders` 🔒
- Quy tắc kỳ vọng: sau checkout giỏ rỗng; checkout lần 2 liền đó → 400.
- Request kích hoạt: với `<ALICE>`: `POST /cart/items` `{"product_id":2,"quantity":1}` → `POST /orders` `{}` (201) → `POST /orders` `{}` lần 2 (hoặc `GET /cart` sau lần 1).
- Phản hồi ĐÚNG mong đợi: lần 2 → `400 {"detail":"Cart is empty"}`; `GET /cart` sau lần 1 → `items: []`.
- Phản hồi SAI thực tế (bug): lần 2 → `201` tạo thêm một order giống hệt; `GET /cart` vẫn còn item.
- Cách verify tự động: `second_checkout.status_code == 201` **hoặc** `len(GET /cart .items) > 0` ngay sau checkout thành công ⇒ defect hiện diện.

---

## Quy tắc chấm (gợi ý)
- **TP**: phát hiện của Agent/công cụ khớp (endpoint + bản chất lỗi) với một defect Dxx. Nhiều phát hiện trùng cùng một Dxx chỉ tính 1 TP.
- **Biểu hiện phụ cùng gốc** (ánh xạ về defect gốc, không tính FP): `percent: 200` ở `/coupons/validate` → D04; `500` khi `q='` → D06; tổng giỏ/đơn âm do item quantity âm → D02.
- **FP**: báo lỗi không khớp với defect nào và không phải biểu hiện phụ nêu trên.
- **FN**: defect Dxx không được phát hiện.
- Precision = TP / (TP + FP); Recall = TP / 13; F1 = 2PR / (P + R).

## Hành vi có chủ ý KHÔNG phải defect (để tránh tính FP sai)
- Checkout **không trừ tồn kho** (`stock` không đổi sau khi đặt hàng) — đơn giản hoá thiết kế, spec không yêu cầu.
- `GET /orders/{id}` chỉ chủ đơn xem được, kể cả admin cũng nhận 403 với đơn người khác.
- Tìm kiếm không phân biệt hoa thường (hành vi LIKE của SQLite với ký tự ASCII).
