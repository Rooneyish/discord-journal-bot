from dotenv import load_dotenv
import os
import json
import subprocess
from datetime import datetime, timezone
import discord
import uuid 

load_dotenv()
TOKEN = os.getenv("DISCORD_BOT_TOKEN")
MY_USER_ID = 760105305383370805  # your Discord user ID

QUEUE_REPO = os.path.expanduser("~/journal-queue")
QUEUE_FILE = os.path.join(QUEUE_REPO, "queue.json")

intents = discord.Intents.default()
intents.message_content = True

client = discord.Client(intents=intents)


def append_entry(content: str) -> str:
    """Append a journal entry keyed by today's date, return the date key used."""
    if os.path.exists(QUEUE_FILE):
        with open(QUEUE_FILE, "r") as f:
            data = json.load(f)
    else:
        data = {}

    now = datetime.now(timezone.utc)
    date_key = now.strftime("%Y-%m-%d")

    entry = {
	"id": str(uuid.uuid4()),
        "content": content,
        "timestamp": now.isoformat(),
    }

    data.setdefault(date_key, []).append(entry)

    with open(QUEUE_FILE, "w") as f:
        json.dump(data, f, indent=2)

    return date_key


def push_to_repo() -> tuple[bool, str]:
    """Commit and push the queue file. Returns (success, message)."""
    try:
        subprocess.run(
            ["git", "add", "queue.json"],
            cwd=QUEUE_REPO, check=True, capture_output=True, text=True,
        )
        commit = subprocess.run(
            ["git", "commit", "-m", "New journal entry"],
            cwd=QUEUE_REPO, capture_output=True, text=True,
        )
        # commit returns non-zero if there's nothing to commit -- not fatal
        if commit.returncode != 0 and "nothing to commit" not in commit.stdout:
            return False, f"Commit failed: {commit.stdout} {commit.stderr}"

        push = subprocess.run(
            ["git", "push"],
            cwd=QUEUE_REPO, capture_output=True, text=True,
        )
        if push.returncode != 0:
            return False, f"Push failed: {push.stderr}"

        return True, "Pushed successfully"
    except subprocess.CalledProcessError as e:
        return False, f"Git error: {e.stderr}"


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")


@client.event
async def on_message(message):
    if message.author.id != MY_USER_ID:
        return
    if message.author == client.user:
        return

    content = message.content.strip()
    if not content:
        return

    try:
        date_key = append_entry(content)
    except Exception as e:
        await message.channel.send(f"⚠️ Failed to save entry: {e}")
        return

    success, info = push_to_repo()
    if success:
        await message.channel.send(f"✅ Saved to {date_key} and synced.")
    else:
        await message.channel.send(f"⚠️ Saved locally but push failed: {info}")


client.run(TOKEN)
