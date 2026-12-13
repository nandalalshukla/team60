"""Resolve approved directory links in the public web index without using student data."""

import asyncio
import json
from http.client import HTTPException, HTTPSConnection
from urllib.parse import parse_qsl, urlencode, urlsplit

from app.api.schemas import OnlineResource, ResourceSearch
from app.core.ratelimit import RateLimiter

MAP_HOST = "maps.google.com"


class ResourceDirectory:
    def __init__(self, repo, key: str, per_minute: int):
        self.repo = repo
        self.key = key
        self.limiter = RateLimiter(per_minute)

    async def search(self, domain: str) -> ResourceSearch:
        rows = await self.repo.online_resource_links(domain)
        if not self.key or not self.limiter.allow("public-resource-search"):
            result = run_resource_search(rows, "")
            if self.key:
                result.web_status = "unavailable"
            return result
        return await asyncio.to_thread(run_resource_search, rows, self.key)


def resource_key(url: str) -> tuple[str, tuple] | None:
    try:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc.lower() != MAP_HOST or parts.fragment:
            return None
        params = tuple(sorted(parse_qsl(parts.query, max_num_fields=8)))
        if parts.path in ("", "/") and not (len(params) == 1 and params[0][0] == "q"):
            return None
        if parts.path not in ("", "/") and not parts.path.startswith("/maps/"):
            return None
        return (parts.path.rstrip("/"), params)
    except ValueError:
        return None


def run_resource_search(rows: list[dict], key: str) -> ResourceSearch:
    resources = [OnlineResource(title=row["name"], url=row["maps_url"]) for row in rows if resource_key(row["maps_url"])]
    if not key or not resources:
        return ResourceSearch(resources=resources, web_status="off")

    # Query text is derived solely from public entries in our directory.
    titles = ['"' + " ".join(r.title.replace('"', "").split())[:45] + '"' for r in resources]
    query = urlencode({"q": f"site:{MAP_HOST} (" + " OR ".join(titles) + ")", "count": 20})
    conn = HTTPSConnection("api.search.brave.com", timeout=6)
    try:
        conn.request("GET", f"/res/v1/web/search?{query}", headers={"X-Subscription-Token": key})
        response = conn.getresponse()
        if response.status != 200:
            return ResourceSearch(resources=resources, web_status="unavailable")
        payload = json.loads(response.read(512_000))
        matches = {
            resource_key(item["url"]) for item in payload.get("web", {}).get("results", [])
            if isinstance(item, dict) and isinstance(item.get("url"), str)
        }
    except (OSError, HTTPException, ValueError, AttributeError, TypeError):
        return ResourceSearch(resources=resources, web_status="unavailable")
    finally:
        conn.close()
    for resource in resources:
        resource.found_online = resource_key(resource.url) in matches
    return ResourceSearch(resources=resources, web_status="searched")
