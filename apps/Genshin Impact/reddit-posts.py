import os
import praw
import requests
import json
import time
import html
from datetime import datetime
from dotenv import load_dotenv

# ===== CONFIGURAÇÕES =====
SUBREDDIT_NAME = os.getenv("SUBREDDIT_NAME", "aww")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")
CACHE_FILE = os.getenv("CACHE_FILE", "seen_posts.json")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT")

required_vars = {
    "REDDIT_CLIENT_ID": REDDIT_CLIENT_ID,
    "REDDIT_CLIENT_SECRET": REDDIT_CLIENT_SECRET,
    "REDDIT_USER_AGENT": REDDIT_USER_AGENT,
    "DISCORD_WEBHOOK_URL": DISCORD_WEBHOOK_URL,
}

missing_vars = [k for k, v in required_vars.items() if not v]
if missing_vars:
    raise ValueError(f"Variáveis de ambiente faltando: {', '.join(missing_vars)}")

# ===== FUNÇÕES AUXILIARES =====
def load_seen_posts():
    try:
        with open(CACHE_FILE, "r") as f:
            return set(json.load(f))
    except FileNotFoundError:
        return set()

def save_seen_posts(seen):
    with open(CACHE_FILE, "w") as f:
        json.dump(list(seen)[-5000:], f)

def extract_media(submission):
    """Extrai URL de mídia do submission."""
    media = {}
    if submission.url.endswith(('.jpg', '.jpeg', '.png', '.gif')):
        media['image_url'] = submission.url
        return media
    if submission.is_video:
        try:
            video_url = submission.media['reddit_video']['fallback_url']
            video_url = video_url.split('?')[0]  # Remove parâmetros
            media['video_url'] = video_url
            return media
        except (KeyError, TypeError):
            pass

    if hasattr(submission, 'is_gallery') and submission.is_gallery:
        try:
            first_media_id = list(submission.media_metadata.keys())[0]
            img_url = submission.media_metadata[first_media_id]['s']['u']
            img_url = html.unescape(img_url)
            media['image_url'] = img_url
            return media
        except (KeyError, IndexError, AttributeError):
            pass
    return media

def build_embed(submission):
    """Constrói o embed do Discord."""
    embed = {
        "title": submission.title,
        "url": f"https://rxddit.com{submission.permalink}",
        "color": 10181046,
        "footer": {
            "text": f"Postado por u/{submission.author} em r/{SUBREDDIT_NAME}"
        },
        "timestamp": datetime.utcfromtimestamp(submission.created_utc).isoformat()
    }

    if submission.selftext:
        embed["description"] = submission.selftext[:500]

    media_info = extract_media(submission)
    if 'image_url' in media_info:
        embed["image"] = {"url": media_info['image_url']}
    elif 'video_url' in media_info:
        embed["video"] = {"url": media_info['video_url']}
    return embed

def send_to_discord(embed):
    """Envia o embed para o webhook."""
    payload = {
        "content": "📢 **Novo post!**",
        "embeds": [embed]
    }
    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json=payload)
        if response.status_code == 204:
            return True
        else:
            print(f"Erro Discord ({response.status_code}): {response.text}")
            return False
    except Exception as e:
        print(f"Erro ao enviar: {e}")
        return False

# ===== FUNÇÃO PRINCIPAL =====
def main():
    reddit = praw.Reddit(
        client_id=REDDIT_CLIENT_ID,
        client_secret=REDDIT_CLIENT_SECRET,
        user_agent=REDDIT_USER_AGENT
    )

    seen_posts = load_seen_posts()
    subreddit = reddit.subreddit(SUBREDDIT_NAME)
    new_posts = subreddit.new(limit=10)

    for submission in reversed(list(new_posts)):
        if submission.id in seen_posts:
            continue
        print(f"Processando: {submission.id} - {submission.title}")

        embed = build_embed(submission)
        success = send_to_discord(embed)

        if success:
            seen_posts.add(submission.id)
            time.sleep(1)
        else:
            print("Falha no envio, não marcar como visto")

    save_seen_posts(seen_posts)

if __name__ == "__main__":
    main()
