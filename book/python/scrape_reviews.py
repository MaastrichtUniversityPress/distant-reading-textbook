# collect Apple Podcast reviews from Apple's public review feed
import asyncio
import json
import sys
import urllib.request

import pandas as pd

IN_BROWSER = sys.platform == "emscripten"
if IN_BROWSER:
    from pyodide.http import pyfetch


async def get_json(url, timeout=15):
    """Fetch one page of the review feed."""
    if IN_BROWSER:
        async def request():
            response = await pyfetch(url)
            if response.status != 200:
                raise RuntimeError(f"HTTP status {response.status}")
            return json.loads(await response.string())
        return await asyncio.wait_for(request(), timeout)

    def request():   # used when running outside the browser
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return json.load(response)
    return await asyncio.to_thread(request)


async def country_reviews(app_id, country, max_pages=10):
    """Return (reviews, error message or None) for one podcast in one country."""
    reviews = []
    try:
        for page in range(1, max_pages + 1):
            url = (f"https://itunes.apple.com/{country}/rss/customerreviews/"
                   f"page={page}/id={app_id}/sortby=mostrecent/json")
            entries = (await get_json(url))["feed"].get("entry", [])
            if isinstance(entries, dict):   # a single review is not wrapped in a list
                entries = [entries]
            if not entries:
                break
            for e in entries:
                if "im:rating" not in e:
                    continue
                reviews.append({
                    "review_id": e["id"]["label"],
                    "rating": int(e["im:rating"]["label"]),
                    "title": e["title"]["label"],
                    "content": e["content"]["label"],
                    "date": e["updated"]["label"],
                    "user_name": e["author"]["name"]["label"],
                    "country": country,
                })
    except Exception as error:
        return reviews, f"{type(error).__name__}: {error}"
    return reviews, None


async def check_connection(app_id):
    """Make one request to see whether Apple can be reached."""
    url = (f"https://itunes.apple.com/us/rss/customerreviews/"
           f"page=1/id={app_id}/sortby=mostrecent/json")
    try:
        feed = (await get_json(url))["feed"]
        print("Connection works." if "entry" in feed else
              "Connection works, but Apple returned no reviews for this test.")
    except Exception as error:
        print("Connection FAILED:", type(error).__name__, error)
        print("Do not continue. Let your tutor know and include this message.")


async def _collect(podcast, countries, limit):
    async def one(country):
        async with limit:
            return country, await country_reviews(podcast["app_id"], country)

    rows, failed = [], []
    tasks = [asyncio.ensure_future(one(c)) for c in countries]
    for done, task in enumerate(asyncio.as_completed(tasks), 1):
        country, (reviews, error) = await task
        rows.extend(reviews)
        if error:
            failed.append((country, error))
        if reviews:
            print(f"  {country}: {len(reviews)} reviews")
        if done % 20 == 0 or done == len(countries):
            print(f"  checked {done} of {len(countries)} countries")
    if failed:
        print(f"  WARNING: {len(failed)} countries had errors, for example {failed[0]}")
    return rows


async def scrape_reviews(podcasts, countries):
    """Return a dictionary with one table of reviews per podcast."""
    countries = [c.lower() for c in countries]
    results = {}
    limit = asyncio.Semaphore(5)   # at most 5 requests at a time

    for podcast in podcasts:
        name = podcast["app_name"]
        print("Collecting:", name)
        rows = await _collect(podcast, countries, limit)
        if not rows:
            print("  No reviews retrieved.")
            continue
        table = pd.DataFrame(rows)
        table["date"] = pd.to_datetime(table["date"], utc=True).dt.strftime("%Y-%m-%d %H:%M:%S")
        table.insert(0, "podcast", name)
        results[name] = table.sort_values("date", ascending=False)
        print(f"  Total: {len(table)} reviews")
    print("Finished.")
    return results
