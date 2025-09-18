from newspaper import Article, build, Config
import json
import time

# Optional: set config so requests have user-agent, timeout etc
config = Config()
config.browser_user_agent = "Mozilla/5.0 (compatible; SimpleScraper/1.0)"
config.request_timeout = 15

SOURCE = 'https://cnn.com'
MAX_ARTICLES = 50

def collect_article_urls(source, max_articles):
    paper = build(source, config=config, memoize_articles=False)
    urls = []
    for art in paper.articles:
        if len(urls) >= max_articles:
            break
        try:
            urls.append(art.url)
        except:
            continue
    return urls

def fetch_and_parse(urls):
    articles = []
    for u in urls:
        print("Processing:", u)
        try:
            art = Article(u, config=config)
            art.download()
            art.parse()
            # optionally art.nlp() if you want summary/keywords
            text = art.text
            title = art.title
            if text and title:
                articles.append({
                    "url": u,
                    "title": title,
                    "text": text
                })
                print("Scraped:", title)
            else:
                print("Skipped (no content):", u)
        except Exception as e:
            print("Error:", u, e)
        time.sleep(1)  # be polite
    return articles

if __name__ == "__main__":
    urls = collect_article_urls(SOURCE, MAX_ARTICLES)
    print(f"Found {len(urls)} urls, fetching content...")
    articles = fetch_and_parse(urls)
    print(f"Got {len(articles)} articles, saving to articles.json")
    with open("articles.json", "w", encoding="utf-8") as f:
        json.dump(articles, f, ensure_ascii=False, indent=2)
