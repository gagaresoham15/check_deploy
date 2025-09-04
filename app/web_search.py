# File: app/web_search.py
from duckduckgo_search import DDGS

def web_search(query: str, num_results: int = 5) -> str:
    context = ""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=num_results))
            if results:
                for r in results:
                    title = r.get("title") or r.get("titles") or "No title"
                    snippet = r.get("body") or r.get("snippet") or "No snippet"
                    url = r.get("href") or r.get("link") or "No URL"

                    context += (
                        f"Title: {title}\n"
                        f"Snippet: {snippet}\n"
                        f"URL: {url}\n\n"
                    )
            else:
                context = "NO_RESULTS"
    except Exception as e:
        context = f"Web search failed: {str(e)}"
    
    return context


# ✅ Test run if executed directly
if __name__ == "__main__":
    query = "who is the pm of india"
    print("Searching DuckDuckGo...\n")
    results = web_search(query, num_results=3)
    print(results)
