from typing import List,Dict,Any,Optional

from config.cache_conf import get_json_cache,set_cache
CATEGORIES_KEY = "news:category"
NEWS_LIST_PREFIX = "news_list:"
NEWS_DETAIL_PREFIX = "news_detail:"
RELATED_NEWS_PREFIX = "news_related:"

async def get_cached_categories():
    return await get_json_cache(CATEGORIES_KEY)

async def set_cache_categories(data: List[Dict[str,Any]],expire: int = 7200):
    return await set_cache(CATEGORIES_KEY,data, expire)


async def get_cache_news_list(category_id: Optional[int], page: int, size: int):
    category_part = category_id if category_id is not None else "all"
    key = f"{NEWS_LIST_PREFIX}{category_part}:{page}:{size}"
    return await get_json_cache(key)


async def set_cache_news_list(
    category_id: Optional[int], page: int, size: int,
    news_list: List[Dict], expire: int = 1800
):
    category_part = category_id if category_id is not None else "all"
    key = f"{NEWS_LIST_PREFIX}{category_part}:{page}:{size}"
    return await set_cache(key, news_list, expire)


async def get_cache_news_detail(news_id: int):
    return await get_json_cache(f"{NEWS_DETAIL_PREFIX}{news_id}")


async def set_cache_news_detail(news_id: int, news_data: Dict, expire: int = 1800):
    return await set_cache(f"{NEWS_DETAIL_PREFIX}{news_id}", news_data, expire)


async def get_cache_related_news(news_id: int, category_id: int, limit: int):
    key = f"{RELATED_NEWS_PREFIX}{news_id}:{category_id}:{limit}"
    return await get_json_cache(key)


async def set_cache_related_news(
    news_id: int, category_id: int, limit: int,
    news_list: List[Dict], expire: int = 600
):
    key = f"{RELATED_NEWS_PREFIX}{news_id}:{category_id}:{limit}"
    return await set_cache(key, news_list, expire)
