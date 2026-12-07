import os
import asyncio
import discord
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
TEST_CHANNEL_ID = int(os.getenv("TEST_CHANNEL_ID", "0"))

if not TOKEN or not OWNER_ID or not TEST_CHANNEL_ID:
    raise RuntimeError("Set DISCORD_TOKEN, OWNER_ID, and TEST_CHANNEL_ID in Railway Variables.")

current_prefix = os.getenv("PREFIX", "!")
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=lambda bot, message: current_prefix, intents=intents)
active_tasks = {}

def is_owner(ctx):
    return ctx.author.id == OWNER_ID

def is_test_channel(ctx):
    return ctx.channel.id == TEST_CHANNEL_ID

async def check_access(ctx):
    if not is_owner(ctx):
        await ctx.reply("This command is restricted to the configured owner.")
        return False
    if not is_test_channel(ctx):
        await ctx.reply("Use this bot only in its configured test channel.")
        return False
    return True

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")

@bot.command()
async def prefix(ctx, new_prefix: str):
    global current_prefix
    if not await check_access(ctx):
        return
    if not 1 <= len(new_prefix) <= 3:
        return await ctx.reply("Prefix must be 1–3 characters.")
    current_prefix = new_prefix
    await ctx.reply(f"Prefix changed to `{current_prefix}`.")

@bot.command()
async def send(ctx, count: int, delay: float, *, message: str):
    if not await check_access(ctx):
        return
    if count < 1 or count > 100000:
        return await ctx.reply("Count must be between 1 and 10000.")
    if delay < 2 or delay > 30:
        return await ctx.reply("Delay must be between 2 and 30 second")
    if ctx.channel.id in active_tasks:
        return await ctx.reply("A test send is already running. Use the stop command.")

    async def sender():
        try:
            for _ in range(count):
                await ctx.send(message)
                await asyncio.sleep(delay)
        except asyncio.CancelledError:
            raise
        except discord.HTTPException as exc:
            print(f"Discord API error: {exc}")
        finally:
            active_tasks.pop(ctx.channel.id, None)

    task = asyncio.create_task(sender())
    active_tasks[ctx.channel.id] = task
    await ctx.reply(f"Started a test send: {count} message(s), {delay:g}s apart.")

@bot.command()
async def stop(ctx):
    if not await check_access(ctx):
        return
    task = active_tasks.get(ctx.channel.id)
    if task and not task.done():
        task.cancel()
        await ctx.reply("Test send stopped.")
    else:
        await ctx.reply("There is no active test send.")

@bot.command()
async def image(ctx):
    if not await check_access(ctx):
        return
    if not ctx.message.attachments:
        return await ctx.reply("Attach one image to this command.")
    attachment = ctx.message.attachments[0]
    if not attachment.content_type or not attachment.content_type.startswith("image/"):
        return await ctx.reply("The attachment must be an image.")
    await ctx.send(file=await attachment.to_file())

@bot.command()
async def reply(ctx, *, message: str):
    if not await check_access(ctx):
        return
    reference = ctx.message.reference
    if not reference or not reference.message_id:
        return await ctx.reply("Use this command as a Discord reply to the message you want to answer.")
    try:
        target = await ctx.channel.fetch_message(reference.message_id)
        await target.reply(message, mention_author=False)
    except discord.HTTPException:
        await ctx.reply("Could not reply to that message.")

bot.run(TOKEN)
