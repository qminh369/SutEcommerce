"""Pydantic v2 request/response models.

The `description` texts are the business-rule oracle that testers and the AI
Agent read. They always describe the CORRECT behaviour of the API.
"""
from pydantic import BaseModel, ConfigDict, Field


# --------------------------------------------------------------------------- #
# Common
# --------------------------------------------------------------------------- #
class Message(BaseModel):
    detail: str = Field(..., description="Human-readable message.")


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
class RegisterRequest(BaseModel):
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description=(
            "Login name, 3-50 characters. MUST be unique across all users: "
            "registering a username that already exists must be rejected with "
            "409 Conflict."
        ),
        examples=["charlie"],
    )
    email: str = Field(
        ...,
        description=(
            "User e-mail address. MUST be a syntactically valid e-mail address "
            "(local-part@domain.tld, e.g. 'charlie@example.com'). An invalid "
            "e-mail address must be rejected with 422 Unprocessable Entity."
        ),
        examples=["charlie@example.com"],
    )
    password: str = Field(
        ...,
        min_length=6,
        max_length=100,
        description="Plain password, 6-100 characters.",
        examples=["charlie123"],
    )


class UserOut(BaseModel):
    id: int = Field(..., description="User id.")
    username: str = Field(..., description="Unique login name.")
    email: str = Field(..., description="User e-mail address.")
    role: str = Field(..., description="Either 'customer' or 'admin'. New registrations are always 'customer'.")


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, description="Login name. Must not be empty (empty -> 422).")
    password: str = Field(..., min_length=1, description="Password. Must not be empty (empty -> 422).")


class TokenOut(BaseModel):
    token: str = Field(..., description="Bearer token. Send it as header 'Authorization: Bearer <token>'.")
    token_type: str = Field("bearer", description="Always 'bearer'.")


# --------------------------------------------------------------------------- #
# Products
# --------------------------------------------------------------------------- #
class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Product name, 1-200 characters.")
    price: float = Field(
        ...,
        description=(
            "Unit price. MUST be strictly greater than 0 (price > 0). A price "
            "of 0 or a negative price must be rejected with 422."
        ),
        examples=[99.5],
    )
    stock: int = Field(
        ...,
        ge=0,
        description="Units available in stock. Must be >= 0.",
        examples=[10],
    )
    description: str = Field("", max_length=2000, description="Free-text product description.")


class Product(BaseModel):
    id: int = Field(..., description="Product id.")
    name: str = Field(..., description="Product name.")
    price: float = Field(..., description="Unit price, a JSON number > 0.")
    stock: int = Field(..., description="Units available in stock (>= 0). 0 means out of stock.")
    description: str = Field(..., description="Free-text product description.")


# --------------------------------------------------------------------------- #
# Cart
# --------------------------------------------------------------------------- #
class CartItemCreate(BaseModel):
    product_id: int = Field(..., description="Id of an existing product. Unknown product -> 404.")
    quantity: int = Field(
        ...,
        description=(
            "Number of units to add. MUST be >= 1 (0 or negative -> 422). "
            "The resulting quantity in the cart MUST NOT exceed the product's "
            "current stock (exceeding stock -> 409 Conflict)."
        ),
        examples=[1],
    )


class CartItemUpdate(BaseModel):
    quantity: int = Field(
        ...,
        ge=1,
        description=(
            "New quantity for this cart line. MUST be >= 1 (0 or negative -> 422) "
            "and MUST NOT exceed the product's current stock (-> 409)."
        ),
        examples=[2],
    )


class CartItem(BaseModel):
    product_id: int = Field(..., description="Product id.")
    name: str = Field(..., description="Product name.")
    unit_price: float = Field(..., description="Current unit price of the product.")
    quantity: int = Field(..., description="Units of this product in the cart (>= 1).")
    subtotal: float = Field(..., description="unit_price x quantity.")


class Cart(BaseModel):
    items: list[CartItem] = Field(..., description="Lines currently in the cart.")
    total: float = Field(
        ...,
        description=(
            "Cart total. MUST equal the sum over all items of "
            "(unit_price x quantity), i.e. the sum of the item subtotals."
        ),
    )


# --------------------------------------------------------------------------- #
# Coupons
# --------------------------------------------------------------------------- #
class CouponValidateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=50, description="Coupon code, case-sensitive.", examples=["SALE10"])


class CouponOut(BaseModel):
    code: str = Field(..., description="Coupon code.")
    percent: float = Field(
        ...,
        description="Discount percentage. Always within the range 0..100 (inclusive).",
    )


# --------------------------------------------------------------------------- #
# Orders
# --------------------------------------------------------------------------- #
class OrderCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"coupon_code": "SALE10"}, {}]})

    coupon_code: str | None = Field(
        None,
        max_length=50,
        description=(
            "Optional coupon code. If given it must be an existing, active "
            "coupon (otherwise 404). The discount is percent% of the subtotal; "
            "a discount can never exceed 100% so the final order total is "
            "ALWAYS >= 0."
        ),
    )


class OrderItem(BaseModel):
    product_id: int = Field(..., description="Product id.")
    quantity: int = Field(..., description="Units ordered.")
    unit_price: float = Field(..., description="Unit price at checkout time.")


class Order(BaseModel):
    id: int = Field(..., description="Order id.")
    user_id: int = Field(..., description="Owner of the order.")
    items: list[OrderItem] = Field(..., description="Order lines, copied from the cart at checkout.")
    subtotal: float = Field(..., description="Sum of unit_price x quantity over all items.")
    discount: float = Field(..., description="Discount amount, 0 <= discount <= subtotal.")
    total: float = Field(..., description="subtotal - discount. ALWAYS >= 0.")
    coupon_code: str | None = Field(None, description="Coupon applied, if any.")
    status: str = Field(..., description="Order status. New orders are 'created'.")
    created_at: str = Field(..., description="Creation timestamp, ISO-8601 UTC.")


# --------------------------------------------------------------------------- #
# Admin
# --------------------------------------------------------------------------- #
class Statistics(BaseModel):
    total_orders: int = Field(..., description="Number of orders in the system (0 when none).")
    total_revenue: float = Field(..., description="Sum of all order totals (0 when there are no orders).")
    average_order_value: float = Field(
        ...,
        description="total_revenue / total_orders. MUST be 0 (not an error) when there are no orders.",
    )
