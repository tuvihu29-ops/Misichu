import os, asyncio, tempfile
from collections import deque
import discord
from discord import app_commands
from discord.ext import commands
import yt_dlp

TOKEN=os.getenv("DISCORD_BOT_TOKEN","").strip()
ALLOWED_USER_ID=os.getenv("ALLOWED_USER_ID","").strip()
if not TOKEN: raise RuntimeError("Set DISCORD_BOT_TOKEN in Railway Variables.")

bot=commands.Bot(command_prefix="!", intents=discord.Intents.default())
queues={}
current={}
YDL={"format":"bestaudio/best","quiet":True,"no_warnings":True,"noplaylist":True}

def allowed(i): return not ALLOWED_USER_ID or str(i.user.id)==ALLOWED_USER_ID

async def ensure_voice(i):
    if not i.guild: return None,"यह command server में चलाएँ।"
    state=getattr(i.user,"voice",None)
    if not state or not state.channel: return None,"पहले Voice Channel में join करें।"
    vc=i.guild.voice_client
    try:
        if vc is None: vc=await state.channel.connect()
        elif vc.channel != state.channel: await vc.move_to(state.channel)
    except Exception as e: return None,f"Voice connection error: {e}"
    return vc,None

def extract(url):
    with yt_dlp.YoutubeDL(YDL) as ydl: info=ydl.extract_info(url,download=False)
    if info and "entries" in info: info=next((x for x in info["entries"] if x),None)
    if not info: raise ValueError("URL से audio जानकारी नहीं मिली।")
    return info["url"],info.get("title","Audio")

def after(gid,error):
    if error: print(f"Playback error guild {gid}: {error}")
    bot.loop.call_soon_threadsafe(asyncio.create_task,next_track(gid))

async def next_track(gid):
    guild=bot.get_guild(gid); vc=guild.voice_client if guild else None
    q=queues.get(gid)
    if not vc or not q: current.pop(gid,None); return
    if not q: current.pop(gid,None); return
    src,title,path=q.popleft(); current[gid]=(src,title,path)
    try:
        audio=discord.FFmpegPCMAudio(src,before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",options="-vn")
        vc.play(audio,after=lambda err:after(gid,err))
        print("Playback started:",title)
    except Exception as e:
        print("FFmpeg/playback failed:",repr(e))
        if path and os.path.exists(path):
            try: os.remove(path)
            except OSError: pass
        await next_track(gid)

async def enqueue(i,src,title,path=None):
    gid=i.guild_id; queues.setdefault(gid,deque()).append((src,title,path))
    vc=i.guild.voice_client
    if vc and not vc.is_playing() and not vc.is_paused(): await next_track(gid)
    await i.followup.send(f"Queue में जोड़ा: **{title}**")

@bot.event
async def on_ready():
    try: print(f"Logged in as {bot.user}; synced {len(await bot.tree.sync())} slash commands.")
    except Exception as e: print("Sync error:",repr(e))

@bot.tree.command(name="join",description="आपके voice channel में bot को join कराएँ")
async def join(i):
    if not allowed(i): return await i.response.send_message("आपको अनुमति नहीं है।",ephemeral=True)
    vc,err=await ensure_voice(i)
    if err: return await i.response.send_message(err,ephemeral=True)
    await i.response.send_message(f"Joined **{vc.channel.name}**")

@bot.tree.command(name="play",description="URL से audio चलाएँ")
@app_commands.describe(url="YouTube या direct audio URL; केवल authorized content")
async def play(i,url:str):
    if not allowed(i): return await i.response.send_message("आपको अनुमति नहीं है।",ephemeral=True)
    if not i.response.is_done(): await i.response.defer(thinking=True)
    vc,err=await ensure_voice(i)
    if err: return await i.followup.send(err,ephemeral=True)
    try:
        src,title=await asyncio.to_thread(extract,url)
        await enqueue(i,src,title)
    except Exception as e:
        print("/play failed:",repr(e))
        await i.followup.send(f"Audio resolve/play error: {e}",ephemeral=True)

@bot.tree.command(name="upload",description="Audio attachment चलाएँ")
@app_commands.describe(file="Audio file, max 25 MB")
async def upload(i,file:discord.Attachment):
    if not allowed(i): return await i.response.send_message("आपको अनुमति नहीं है।",ephemeral=True)
    if not i.response.is_done(): await i.response.defer(thinking=True)
    vc,err=await ensure_voice(i)
    if err: return await i.followup.send(err,ephemeral=True)
    if file.size>25*1024*1024: return await i.followup.send("File 25 MB से छोटी रखें।",ephemeral=True)
    fd,path=tempfile.mkstemp(suffix=os.path.splitext(file.filename)[1] or ".audio"); os.close(fd)
    try:
        await file.save(path); await enqueue(i,path,file.filename,path)
    except Exception as e:
        try: os.remove(path)
        except OSError: pass
        await i.followup.send(f"Upload error: {e}",ephemeral=True)

@bot.tree.command(name="pause",description="Audio pause करें")
async def pause(i):
    if not allowed(i): return await i.response.send_message("अनुमति नहीं है।",ephemeral=True)
    vc=i.guild.voice_client if i.guild else None
    if vc and vc.is_playing(): vc.pause(); await i.response.send_message("Audio pause किया।")
    else: await i.response.send_message("अभी audio नहीं चल रहा।",ephemeral=True)

@bot.tree.command(name="resume",description="Paused audio resume करें")
async def resume(i):
    if not allowed(i): return await i.response.send_message("अनुमति नहीं है।",ephemeral=True)
    vc=i.guild.voice_client if i.guild else None
    if vc and vc.is_paused(): vc.resume(); await i.response.send_message("Audio resume किया।")
    else: await i.response.send_message("कोई paused audio नहीं है।",ephemeral=True)

@bot.tree.command(name="skip",description="अगला track चलाएँ")
async def skip(i):
    if not allowed(i): return await i.response.send_message("अनुमति नहीं है।",ephemeral=True)
    vc=i.guild.voice_client if i.guild else None
    if vc and (vc.is_playing() or vc.is_paused()): vc.stop(); await i.response.send_message("Skip किया।")
    else: await i.response.send_message("अभी audio नहीं चल रहा।",ephemeral=True)

@bot.tree.command(name="stop",description="Audio stop और queue clear")
async def stop(i):
    if not allowed(i): return await i.response.send_message("अनुमति नहीं है।",ephemeral=True)
    gid=i.guild_id; queues[gid]=deque()
    vc=i.guild.voice_client if i.guild else None
    if vc and (vc.is_playing() or vc.is_paused()): vc.stop()
    item=current.pop(gid,None)
    if item and item[2] and os.path.exists(item[2]):
        try: os.remove(item[2])
        except OSError: pass
    await i.response.send_message("Audio बंद और queue साफ।")

@bot.tree.command(name="queue",description="Queue देखें")
async def queue_cmd(i):
    if not allowed(i): return await i.response.send_message("अनुमति नहीं है।",ephemeral=True)
    q=queues.get(i.guild_id,deque())
    if not q: return await i.response.send_message("Queue खाली है।")
    await i.response.send_message("**Queue:**\\n"+"\\n".join(f"{n+1}. {x[1]}" for n,x in enumerate(list(q)[:10])))

@bot.tree.command(name="volume",description="Volume 1–200 percent")
@app_commands.describe(percent="1 से 200")
async def volume(i,percent:app_commands.Range[int,1,200]):
    if not allowed(i): return await i.response.send_message("अनुमति नहीं है।",ephemeral=True)
    vc=i.guild.voice_client if i.guild else None
    if vc and vc.source and hasattr(vc.source,"volume"):
        vc.source.volume=percent/100; await i.response.send_message(f"Volume {percent}%")
    else: await i.response.send_message("अभी audio source नहीं चल रहा।",ephemeral=True)

@bot.tree.command(name="leave",description="Voice channel छोड़ें")
async def leave(i):
    if not allowed(i): return await i.response.send_message("अनुमति नहीं है।",ephemeral=True)
    vc=i.guild.voice_client if i.guild else None
    if vc:
        vc.stop(); await vc.disconnect(); queues[i.guild_id]=deque()
        await i.response.send_message("Voice channel छोड़ दिया।")
    else: await i.response.send_message("Bot voice channel में नहीं है।",ephemeral=True)

bot.run(TOKEN)
