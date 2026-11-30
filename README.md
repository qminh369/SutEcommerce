# SUT — Online Shop API (có seeded defects)

REST API bán hàng online nhỏ (FastAPI + SQLite) dùng làm **System Under Test** cho đề tài
"AI Agent tự động kiểm thử API phần mềm bán hàng online". App **cố ý chứa 13 lỗi cài cắm**
(xem `GROUND_TRUTH.md` — chỉ dùng khi chấm điểm). **Không sửa các lỗi này.**

## Yêu cầu
- Windows, Python 3.11 (đã thử với 3.12), không cần Docker/WSL.

## Cài đặt
```powershell
cd sut_ecommerce
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Chạy
```powershell
python seed.py                                   # tạo/reset shop.db về dữ liệu mẫu
uvicorn app.main:app --reload --port 8000
```
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI JSON: http://127.0.0.1:8000/openapi.json
- Nếu `shop.db` chưa có, app tự tạo + seed khi khởi động.

## Reset dữ liệu
`python seed.py` — drop toàn bộ bảng, tạo lại và nạp dữ liệu mẫu. Idempotent, chạy được cả khi
server đang chạy; sau reset các id luôn giống nhau. **Nên reset trước mỗi lượt kiểm thử** (D11 chỉ
lộ khi chưa có order).

## Xuất lại OpenAPI spec
```powershell
python export_openapi.py      # ghi openapi.json
```

## Tài khoản mẫu
| Username | Password | Role |
|---|---|---|
| admin | admin123 | admin |
| alice | alice123 | customer |
| bob | bob123 | customer |

Đăng nhập: `POST /auth/login` → `{"token": "tok_..."}`; gửi header `Authorization: Bearer <token>`.

## Sản phẩm mẫu
| id | Tên | Giá | Tồn kho |
|---|---|---|---|
| 1 | Laptop | 1000 | 5 |
| 2 | Mouse | 20 | 100 |
| 3 | Keyboard | 45 | 50 |
| 4 | Monitor | 300 | 10 |
| 5 | USB Cable | 8 | 0 (hết hàng) |

## Coupon mẫu
| Code | Percent | Active |
|---|---|---|
| SALE10 | 10 | ✔ |
| SALE50 | 50 | ✔ |
| EXPIRED | 20 | ✘ |
| MEGA200 | 200 | ✔ |

## Endpoints
| Method | Path | Auth |
|---|---|---|
| POST | /auth/register | – |
| POST | /auth/login | – |
| GET | /products | – |
| GET | /products/search?q= | – |
| GET | /products/{id} | – |
| POST | /products | admin |
| POST | /cart/items | user |
| PUT | /cart/items/{product_id} | user |
| GET | /cart | user |
| DELETE | /cart/items/{product_id} | user |
| POST | /coupons/validate | – |
| POST | /orders | user |
| GET | /orders/{id} | user |
| GET | /admin/statistics | admin |

## Tự kiểm tra (chỉ cho nhóm SUT / người chấm)
Khi server đang chạy:
```powershell
python verify_defects.py              # 31 happy-path + 13 defect checks, kết thúc bằng reset DB
```
Kết quả mong đợi: `44/44 checks as expected.`

## Cấu trúc
```
app/main.py         FastAPI app + metadata OpenAPI
app/db.py           sqlite3, schema, dữ liệu seed
app/schemas.py      Pydantic models + mô tả nghiệp vụ (oracle cho Agent)
app/security.py     token giả "tok_"+base64(username), get_current_user / require_admin
app/routers/*.py    auth, products, cart, coupons, orders, admin
seed.py             reset DB
export_openapi.py   xuất openapi.json
verify_defects.py   script tái hiện 13 defect (ground truth — không đưa cho nhóm Agent)
GROUND_TRUTH.md     bảng defect để chấm điểm
```
Trong code, mỗi lỗi cài cắm được đánh dấu bằng comment `# SEEDED DEFECT Dxx`.
Khi giao cho nhóm Agent chỉ đưa `openapi.json` và URL server, không đưa source code.
