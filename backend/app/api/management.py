import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_db
from app.models import Conversation, HumanHandoff, Message, Order, OrderItem, Product, Tenant
from app.services.catalog_assistant import answer_from_catalog

router = APIRouter(tags=["store management"])


class ProductInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="JOD", min_length=3, max_length=3)
    in_stock: bool = False
    is_active: bool = True


class ConversationInput(BaseModel):
    channel: str = "facebook_messenger"
    customer_platform_id: str = Field(min_length=1, max_length=160)


class MessageInput(BaseModel):
    platform_message_id: str = Field(min_length=1, max_length=180)
    direction: str = Field(pattern="^(inbound|outbound)$")
    content: str = Field(min_length=1)


class AssistantInput(BaseModel):
    platform_message_id: str = Field(min_length=1, max_length=180)
    text: str = Field(min_length=1, max_length=4000)


class OrderLineInput(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(gt=0, le=100)


class OrderInput(BaseModel):
    conversation_id: uuid.UUID
    items: list[OrderLineInput] = Field(min_length=1)
    customer_name: str = ""
    delivery_address: str = ""


async def require_tenant(db: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = await db.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Store not found")
    return tenant


@router.post("/tenants/{tenant_id}/products", status_code=201)
async def create_product(tenant_id: uuid.UUID, data: ProductInput, db: AsyncSession = Depends(get_db)):
    await require_tenant(db, tenant_id)
    product = Product(tenant_id=tenant_id, **data.model_dump())
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


@router.get("/tenants/{tenant_id}/products")
async def list_products(tenant_id: uuid.UUID, include_inactive: bool = False, db: AsyncSession = Depends(get_db)):
    await require_tenant(db, tenant_id)
    query = select(Product).where(Product.tenant_id == tenant_id)
    if not include_inactive:
        query = query.where(Product.is_active.is_(True))
    result = await db.scalars(query.order_by(Product.name))
    return list(result.all())


@router.patch("/tenants/{tenant_id}/products/{product_id}")
async def update_product(tenant_id: uuid.UUID, product_id: uuid.UUID, data: ProductInput, db: AsyncSession = Depends(get_db)):
    product = await db.scalar(select(Product).where(Product.id == product_id, Product.tenant_id == tenant_id))
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    for key, value in data.model_dump().items():
        setattr(product, key, value)
    await db.commit()
    await db.refresh(product)
    return product


@router.delete("/tenants/{tenant_id}/products/{product_id}", status_code=204)
async def archive_product(tenant_id: uuid.UUID, product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    product = await db.scalar(select(Product).where(Product.id == product_id, Product.tenant_id == tenant_id))
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False
    await db.commit()


@router.post("/tenants/{tenant_id}/conversations", status_code=201)
async def create_conversation(tenant_id: uuid.UUID, data: ConversationInput, db: AsyncSession = Depends(get_db)):
    await require_tenant(db, tenant_id)
    existing = await db.scalar(select(Conversation).where(
        Conversation.tenant_id == tenant_id,
        Conversation.channel == data.channel,
        Conversation.customer_platform_id == data.customer_platform_id,
    ))
    if existing:
        return existing
    conversation = Conversation(tenant_id=tenant_id, **data.model_dump())
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


@router.get("/tenants/{tenant_id}/conversations")
async def list_conversations(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await require_tenant(db, tenant_id)
    result = await db.scalars(
        select(Conversation).where(Conversation.tenant_id == tenant_id).order_by(Conversation.id.desc())
    )
    return list(result.all())


@router.post("/conversations/{conversation_id}/messages", status_code=201)
async def store_message(conversation_id: uuid.UUID, data: MessageInput, db: AsyncSession = Depends(get_db)):
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    existing = await db.scalar(select(Message).where(
        Message.conversation_id == conversation_id,
        Message.platform_message_id == data.platform_message_id,
    ))
    if existing:
        return existing
    message = Message(conversation_id=conversation_id, **data.model_dump())
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


@router.get("/conversations/{conversation_id}/messages")
async def list_messages(conversation_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)
    )
    return list(result.all())


@router.post("/tenants/{tenant_id}/orders", status_code=201)
async def create_order(tenant_id: uuid.UUID, data: OrderInput, db: AsyncSession = Depends(get_db)):
    conversation = await db.scalar(select(Conversation).where(
        Conversation.id == data.conversation_id, Conversation.tenant_id == tenant_id
    ))
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found for this store")
    order = Order(
        tenant_id=tenant_id,
        conversation_id=data.conversation_id,
        customer_name=data.customer_name,
        delivery_address=data.delivery_address,
        currency="JOD",
        status="pending_confirmation",
        total_amount=Decimal("0.00"),
    )
    total = Decimal("0.00")
    for line in data.items:
        product = await db.scalar(select(Product).where(
            Product.id == line.product_id,
            Product.tenant_id == tenant_id,
            Product.is_active.is_(True),
            Product.in_stock.is_(True),
        ))
        if product is None:
            raise HTTPException(status_code=400, detail="A selected product is unavailable")
        line_total = product.price * line.quantity
        total += line_total
        order.items.append(OrderItem(
            product_id=product.id,
            product_name=product.name,
            unit_price=product.price,
            quantity=line.quantity,
            line_total=line_total,
        ))
    order.total_amount = total
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return order


@router.post("/orders/{order_id}/confirm")
async def confirm_order(order_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    order = await db.scalar(select(Order).options(selectinload(Order.items)).where(Order.id == order_id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != "pending_confirmation":
        raise HTTPException(status_code=409, detail="Only pending orders can be confirmed")
    order.status = "confirmed"
    await db.commit()
    await db.refresh(order)
    return order


@router.post("/conversations/{conversation_id}/handoff", status_code=201)
async def open_handoff(conversation_id: uuid.UUID, reason: str = "customer_requested", db: AsyncSession = Depends(get_db)):
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    handoff = await db.scalar(select(HumanHandoff).where(HumanHandoff.conversation_id == conversation_id))
    if handoff is None:
        handoff = HumanHandoff(conversation_id=conversation_id, reason=reason, status="open")
        db.add(handoff)
    else:
        handoff.status = "open"
        handoff.reason = reason
    conversation.status = "human_pending"
    await db.commit()
    await db.refresh(handoff)
    return handoff


@router.post("/handoffs/{handoff_id}/resolve")
async def resolve_handoff(handoff_id: uuid.UUID, assigned_to: str = "", db: AsyncSession = Depends(get_db)):
    handoff = await db.scalar(select(HumanHandoff).options(selectinload(HumanHandoff.conversation)).where(HumanHandoff.id == handoff_id))
    if handoff is None:
        raise HTTPException(status_code=404, detail="Handoff not found")
    handoff.status = "resolved"
    handoff.assigned_to = assigned_to or None
    handoff.conversation.status = "bot_active"
    await db.commit()
    await db.refresh(handoff)
    return handoff


@router.post("/conversations/{conversation_id}/assistant-reply")
async def assistant_reply(conversation_id: uuid.UUID, data: AssistantInput, db: AsyncSession = Depends(get_db)):
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    inbound = await db.scalar(select(Message).where(
        Message.conversation_id == conversation_id,
        Message.platform_message_id == data.platform_message_id,
    ))
    if inbound is not None:
        return {"reply": None, "duplicate": True, "requires_human": conversation.status == "human_pending"}

    db.add(Message(
        conversation_id=conversation_id,
        platform_message_id=data.platform_message_id,
        direction="inbound",
        content=data.text,
    ))
    if conversation.status == "human_pending":
        await db.commit()
        return {"reply": None, "duplicate": False, "requires_human": True, "grounded": False}

    result = await answer_from_catalog(db, conversation.tenant_id, data.text)
    if result.requires_human:
        handoff = await db.scalar(select(HumanHandoff).where(HumanHandoff.conversation_id == conversation_id))
        if handoff is None:
            db.add(HumanHandoff(conversation_id=conversation_id, reason="insufficient_catalog_data", status="open"))
        else:
            handoff.status = "open"
            handoff.reason = "insufficient_catalog_data"
        conversation.status = "human_pending"

    db.add(Message(
        conversation_id=conversation_id,
        platform_message_id=f"assistant:{uuid.uuid4()}",
        direction="outbound",
        content=result.text,
    ))
    await db.commit()
    return {"reply": result.text, "duplicate": False, "requires_human": result.requires_human, "grounded": result.grounded}


@router.post("/orders/{order_id}/cancel")
async def cancel_order(order_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    order = await db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in {"pending_confirmation", "confirmed"}:
        raise HTTPException(status_code=409, detail="This order cannot be cancelled")
    order.status = "cancelled"
    await db.commit()
    await db.refresh(order)
    return order
