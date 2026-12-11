from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Product


@dataclass(frozen=True)
class CatalogAnswer:
    text: str
    grounded: bool
    requires_human: bool = False


async def answer_from_catalog(db: AsyncSession, tenant_id: UUID, question: str) -> CatalogAnswer:
    """Return only facts present in this tenant's active catalog."""
    products = await db.scalars(
        select(Product).where(
            Product.tenant_id == tenant_id,
            Product.is_active.is_(True),
        )
    )
    normalized = question.casefold()
    matches = [p for p in products.all() if p.name.casefold() in normalized]
    if len(matches) == 1:
        product = matches[0]
        availability = "متوفر حالياً" if product.in_stock else "غير متوفر حالياً"
        return CatalogAnswer(
            text=f"{product.name}: السعر {product.price} {product.currency}. {availability}. {product.description}".strip(),
            grounded=True,
        )
    return CatalogAnswer(
        text="لم أجد معلومات مؤكدة كافية في كتالوج المتجر للإجابة عن هذا السؤال. سأحوّل المحادثة إلى موظف لمساعدتك.",
        grounded=False,
        requires_human=True,
    )
