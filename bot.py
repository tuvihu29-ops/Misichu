import os
import asyncio
import tempfile
from collections import deque
from urllib.parse import urlparse

import discord
from discord import app_commands
from discord.ext import commands
import yt_dlp

TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()
ALLOWED_USER_ID = os.getenv("ALLOWED_USER_ID", "").strip()  # optional: restrict commands to one Discord user

if not TOKEN:
    raise RuntimeError("Set DISCORD_BOT_TOKEN in Railway Variables.")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

queues = {}  # guild_id -> deque[(source, title, temp_path)]
current = {} # guild_id -> (source, title, temp_path)

YDL_OPTIONS = {
    "format": "bestaudio/best",
    "quiet": True,
    "no_warnings": True,
    "noplaylist": True,
    "default_search": "ytsearch",
    "extract_flat": False,
}

def allowed(interaction: discord.Interaction) -> bool:
    return not ALLOWED_USER_ID or str(interaction.user.id) == ALLOWED_USER_ID

async def ensure_voice(interaction: discord.Interaction):
    if not interaction.guild:
        await interaction.response.send_message("यह command server में चलाएँ।", ephemeral=True)
        return None
    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.response.send_message("पहले किसी voice channel में join करें।", ephemeral=True)
        return None
    vc = interaction.guild.voice_client
    if vc is None:
        vc = await interaction.user.voice.channel.connect()
    elif vc.channel != interaction.user.voice.channel:
        await vc.move_to(interaction.user.voice.channel)
    return vc

def extract_audio(url: str):
    with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
        info = ydl.extract_info(url, download=False)
    if "entries" in info:
        info = next((entry for entry in info["entries"] if entry), None)
    if not info:
        raise ValueError("URL से audio जानकारी नहीं मिली।")
    return info["url"], info.get("title", "Audio")

def after_play(guild_id: int, error):
    if error:
        print(f"Playback error in guild {guild_id}: {error}")
    bot.loop.call_soon_threadsafe(asyncio.create_task, play_next(guild_id))

async def play_next(guild_id: int):
    vc = bot.get_guild(guild_id).voice_client if bot.get_guild(guild_id) else None
    q = queues.get(guild_id)
    if not vc or not q:
        current.pop(guild_id, None)
        return
    if not q:
        current.pop(guild_id, None)
        return
    source, title, temp_path = q.popleft()
    current[guild_id] = (source, title, temp_path)
    try:
        audio = discord.FFmpegPCMAudio(source, before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5", options="-vn")
        vc.play(audio, after=lambda err: after_play(guild_id, err))
    except Exception as e:
        print("Could not start audio:", e)
        if temp_path and os.path.exists(temp_path):
            try: os.remove(temp_path)
            except OSError: pass
        await play_next(guild_id)

async def enqueue(interaction: discord.Interaction, source: str, title: str, temp_path=None):
    guild_id = interaction.guild_id
    q = queues.setdefault(guild_id, deque())
    q.append((source, title, temp_path))
    vc = interaction.guild.voice_client
    if vc and not vc.is_playing() and not vc.is_paused():
        await play_next(guild_id)
    await interaction.followup.send(f"Queue में जोड़ दिया: **{title}**")

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Logged in as {bot.user}; synced {len(synced)} slash commands.")
    except Exception as e:
        print("Command sync error:", e)

@bot.tree.command(name="join", description="आपके voice channel में bot को join कराएँ")
async def join(interaction: discord.Interaction):
    if not allowed(interaction):
        return await interaction.response.send_message("आपको इस bot को चलाने की अनुमति नहीं है।", ephemeral=True)
    vc = await ensure_voice(interaction)
    if vc:
        await interaction.response.send_message(f"Joined **{vc.channel.name}**")

@bot.tree.command(name="play", description="URL (YouTube या direct audio URL) से audio चलाएँ")
@app_commands.describe(url="Audio URL; केवल वह content चलाएँ जिसके उपयोग की अनुमति आपके पास है")
async def play(interaction: discord.Interaction, url: str):
    if not allowed(interaction):
        return await interaction.response.send_message("आपको इस bot को चलाने की अनुमति नहीं है।", ephemeral=True)
    await interaction.response.defer()
    vc = await ensure_voice(interaction)
    if not vc:
        return
    try:
        source, title = await asyncio.to_thread(extract_audio, url)
        await enqueue(interaction, source, title)
    except Exception as e:
        await interaction.followup.send(f"URL से audio नहीं चला: {e}", ephemeral=True)

@bot.tree.command(name="upload", description="अपनी audio recording attachment से चलाएँ")
@app_commands.describe(file="Audio file (MP3, WAV, OGG आदि)")
async def upload(interaction: discord.Interaction, file: discord.Attachment):
    if not allowed(interaction):
        return await interaction.response.send_message("आपको इस bot को चलाने की अनुमति नहीं है।", ephemeral=True)
    await interaction.response.defer()
    vc = await ensure_voice(interaction)
    if not vc:
        return
    if file.size > 25 * 1024 * 1024:
        return await interaction.followup.send("File 25 MB से छोटी रखें।", ephemeral=True)
    suffix = os.path.splitext(file.filename)[1] or ".audio"
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    try:
        await file.save(path)
        await enqueue(interaction, path, file.filename, path)
    except Exception as e:
        try: os.remove(path)
        except OSError: pass
        await interaction.followup.send(f"Upload में समस्या: {e}", ephemeral=True)

@bot.tree.command(name="pause", description="चलता हुआ audio pause करें")
async def pause(interaction: discord.Interaction):
    if not allowed(interaction):
        return await interaction.response.send_message("अनुमति नहीं है।", ephemeral=True)
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc and vc.is_playing():
        vc.pause()
        await interaction.response.send_message("Audio pause कर दिया।")
    else:
        await interaction.response.send_message("अभी audio नहीं चल रहा।", ephemeral=True)

@bot.tree.command(name="resume", description="Paused audio resume करें")
async def resume(interaction: discord.Interaction):
    if not allowed(interaction):
        return await interaction.response.send_message("अनुमति नहीं है।", ephemeral=True)
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc and vc.is_paused():
        vc.resume()
        await interaction.response.send_message("Audio resume कर दिया।")
    else:
        await interaction.response.send_message("कोई paused audio नहीं है।", ephemeral=True)

@bot.tree.command(name="skip", description="अगला audio चलाएँ")
async def skip(interaction: discord.Interaction):
    if not allowed(interaction):
        return await interaction.response.send_message("अनुमति नहीं है।", ephemeral=True)
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc and (vc.is_playing() or vc.is_paused()):
        vc.stop()
        await interaction.response.send_message("Skip किया।")
    else:
        await interaction.response.send_message("अभी audio नहीं चल रहा।", ephemeral=True)

@bot.tree.command(name="stop", description="Audio रोकें और queue साफ करें")
async def stop(interaction: discord.Interaction):
    if not allowed(interaction):
        return await interaction.response.send_message("अनुमति नहीं है।", ephemeral=True)
    guild_id = interaction.guild_id
    queues[guild_id] = deque()
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc and (vc.is_playing() or vc.is_paused()):
        vc.stop()
    item = current.pop(guild_id, None)
    if item and item[2] and os.path.exists(item[2]):
        try: os.remove(item[2])
        except OSError: pass
    await interaction.response.send_message("Audio बंद और queue साफ।")

@bot.tree.command(name="queue", description="Queue में रखे audio देखें")
async def queue_cmd(interaction: discord.Interaction):
    if not allowed(interaction):
        return await interaction.response.send_message("अनुमति नहीं है।", ephemeral=True)
    q = queues.get(interaction.guild_id, deque())
    if not q:
        return await interaction.response.send_message("Queue खाली है।")
    lines = [f"{i+1}. {item[1]}" for i, item in enumerate(list(q)[:10])]
    await interaction.response.send_message("**Queue:**\n" + "\n".join(lines))

@bot.tree.command(name="volume", description="Volume 1–200 प्रतिशत सेट करें")
@app_commands.describe(percent="1 से 200")
async def volume(interaction: discord.Interaction, percent: app_commands.Range[int, 1, 200]):
    if not allowed(interaction):
        return await interaction.response.send_message("अनुमति नहीं है।", ephemeral=True)
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc and vc.source and hasattr(vc.source, "volume"):
        vc.source.volume = percent / 100
        await interaction.response.send_message(f"Volume {percent}% कर दिया।")
    else:
        await interaction.response.send_message("अभी ऐसा audio source नहीं चल रहा।", ephemeral=True)

@bot.tree.command(name="leave", description="Voice channel से bot को बाहर निकालें")
async def leave(interaction: discord.Interaction):
    if not allowed(interaction):
        return await interaction.response.send_message("अनुमति नहीं है।", ephemeral=True)
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc:
        vc.stop()
        await vc.disconnect()
        queues[interaction.guild_id] = deque()
        await interaction.response.send_message("Voice channel छोड़ दिया।")
    else:
        await interaction.response.send_message("Bot voice channel में नहीं है।", ephemeral=True)

bot.run(TOKEN)
