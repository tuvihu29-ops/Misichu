# Discord Audio Bot (Railway)

Commands (slash):
- `/join` — join your voice channel
- `/play url:` — play a URL (YouTube/direct audio; only content you own or have permission to use)
- `/upload file:` — play an audio file attachment (up to 25 MB)
- `/pause`, `/resume`, `/skip`, `/stop`
- `/queue`, `/volume percent:`, `/leave`

## Deploy to Railway
1. Create a Discord application and bot in the Discord Developer Portal.
2. Invite the bot to your server with `bot` and `applications.commands` scopes and permissions to view channels, send messages, connect, and speak.
3. Push this folder to a GitHub repository.
4. Create a Railway project from that GitHub repo.
5. In Railway Variables set:
   - `DISCORD_BOT_TOKEN` = your bot token
   - `ALLOWED_USER_ID` = (optional) your Discord numeric user ID to restrict commands
6. Deploy. Railway worker logs should say the bot logged in and slash commands synced.

## Notes
- Never publish your bot token in GitHub or share it. If exposed, reset it in Discord Developer Portal.
- This is a Discord bot token, not a user-account token/self-bot token.
- Railway runtime must have FFmpeg available for Discord voice playback. If the deploy image does not include FFmpeg, add it to the Railway build environment.
- Audio URLs and YouTube availability can change; use only material you are authorized to play. The bot does not save permanent recordings.
- This bot plays audio files/streams; it does not record members' live voice chat.
