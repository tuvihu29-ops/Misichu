# Discord Audio Bot — patched

This version addresses the interaction acknowledgement issue by guarding defer() and making ensure_voice() return an error instead of sending a second initial response.

Railway Variables:
- DISCORD_BOT_TOKEN = Discord bot token (keep private)
- ALLOWED_USER_ID = your numeric Discord user ID (optional)
- RAILPACK_DEPLOY_APT_PACKAGES = ffmpeg (for FFmpeg runtime, if needed)

Upload/replace bot.py in your GitHub repo with this ZIP's bot.py, then redeploy Railway. Slash commands: /join, /play, /upload, /pause, /resume, /skip, /stop, /queue, /volume, /leave.

Note: YouTube audio resolution may vary based on source restrictions and Railway. This is a fix attempt, not live-tested in your service. Play only audio you have permission to use.
