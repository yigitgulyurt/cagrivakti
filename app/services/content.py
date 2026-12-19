from flask import current_app

from app.extensions import cache, db
from app.models import DailyContent, Guide
from .locations import get_current_date


def select_content(category, today):
    """Önbellek boşalsa da gün içinde aynı kaydı kullan."""
    entries = DailyContent.query.filter_by(category=category, is_active=True)
    selected = entries.filter_by(last_shown=today).order_by(DailyContent.id).first()
    if selected:
        return selected

    content = entries.order_by(
        DailyContent.last_shown.isnot(None), DailyContent.last_shown.asc(), db.func.random()
    ).first()
    if content:
        content.last_shown = today
        db.session.commit()
    return content


def get_daily_content():
    return _daily_content(get_current_date().date())


@cache.memoize(timeout=86400)
def _daily_content(today):
    """İstanbul takvim gününe göre aynı içeriği sun."""
    try:
        content = select_content("daily", today)
        if content:
            return content.to_dict()
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Daily content error: {e}")
    return {
        "type": "hadis",
        "text": "Cennet'in sekiz kapısından biri 'Reyyan' adını taşır ki, buradan ancak oruçlular girer.",
        "source": "Buhârî, Savm, 4"
    }


def get_guide_summaries(limit=None):
    """Kartlar için yazı gövdesini yüklemeden aktif rehberleri getir."""
    try:
        query = db.session.query(
            Guide.slug, Guide.title, Guide.description, Guide.category, Guide.updated_at
        ).filter(Guide.is_active.is_(True)).order_by(Guide.updated_at.desc())
        if limit is not None:
            query = query.limit(limit)
        return [
            {"slug": slug, "title": title, "description": description,
             "category": category, "last_updated": updated.date().isoformat() if updated else None}
            for slug, title, description, category, updated in query
        ]
    except Exception:
        current_app.logger.exception("Rehber özetleri alınamadı")
        return []


def get_guides():
    """Tüm bilgi köşesi yazılarını veritabanından döndürür."""
    try:
        guides = Guide.query.filter_by(is_active=True).order_by(Guide.updated_at.desc()).all()
        return [guide.to_dict() for guide in guides]
    except Exception as e:
        current_app.logger.error(f"Get guides error: {e}")
    return []

def get_guide_by_slug(slug):
    """Slug'a göre tek bir bilgi köşesi yazısı veritabanından döndürür."""
    try:
        guide = Guide.query.filter_by(slug=slug, is_active=True).first()
        if guide:
            return guide.to_dict()
    except Exception as e:
        current_app.logger.error(f"Get guide by slug error: {e}")
    return None
