from html import unescape
from html.parser import HTMLParser

from sqlalchemy import or_, select

from config.db_config import AsyncSessionLocal
from models.news import News
from schemas.agent import SearchNewsArgs


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        elif tag in ("p", "br", "div", "li"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_text(content):
    parser = PlainText()
    parser.feed(content or "")
    return unescape("".join(parser.parts)).strip()


def search_statement(args: SearchNewsArgs):
    # autoescape 防止 %、_ 被当成通配符，SQL 参数由 SQLAlchemy 绑定。
    stmt = select(News).where(or_(
        News.title.contains(args.keyword, autoescape=True),
        News.description.contains(args.keyword, autoescape=True),
    ))
    if args.category_id is not None:
        stmt = stmt.where(News.category_id == args.category_id)
    if args.start_time:
        stmt = stmt.where(News.publish_time >= args.start_time)
    if args.end_time:
        stmt = stmt.where(News.publish_time <= args.end_time)
    return stmt.order_by(News.publish_time.desc(), News.id.desc()).limit(args.limit)


def metadata(news):
    return {
        "id": news.id, "title": news.title,
        "description": news.description or "",
        "publish_time": news.publish_time.isoformat() if news.publish_time else None,
        "category_id": news.category_id,
        "url": f"/api/news/detail?id={news.id}",
    }


async def search_news(args: SearchNewsArgs):
    # 每次工具执行独立开关会话，等待模型时不占用数据库连接。
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(search_statement(args))).scalars().all()
        return [metadata(news) for news in rows]


async def read_news(news_id: int):
    async with AsyncSessionLocal() as db:
        news = (await db.execute(select(News).where(News.id == news_id))).scalar_one_or_none()
        if news is None:
            return None
        content = plain_text(news.content)
        return {**metadata(news), "content": content[:6000], "truncated": len(content) > 6000}
