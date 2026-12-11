from dataclasses import dataclass

@dataclass(frozen=True)
class AssistantReply:
    text: str
    requires_human: bool = False

def build_safe_fallback_reply(customer_text: str) -> AssistantReply:
    """Safe MVP fallback; never invent shop-specific facts."""
    normalized = customer_text.casefold()
    if any(word in normalized for word in ("موظف", "انسان", "إنسان", "شخص", "شكوى")):
        return AssistantReply(
            "سأحوّل محادثتك إلى موظف من المتجر لمساعدتك.",
            requires_human=True,
        )
    return AssistantReply(
        "أهلاً بك! وصلت رسالتك. حتى أقدم لك معلومات دقيقة عن المنتجات والأسعار والتوصيل، نحتاج إلى ربط بيانات المتجر أولاً. يمكنني تحويلك إلى موظف للمساعدة."
    )
