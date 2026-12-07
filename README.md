# Discord Test Bot (GitHub + Railway)

This bot is intended for a private test channel. It restricts commands to one owner and one configured channel. Sending is deliberately limited to 5 messages with a minimum 2-second delay.

## Files
- `bot.py` — bot code
- `requirements.txt` — Python dependency
- `Procfile` — Railway worker start command

## 1. Create the Discord bot
1. In the Discord Developer Portal, create an application and add a Bot.
2. Copy the bot token. Keep it secret.
3. Under Bot settings, enable **Message Content Intent**.
4. Invite the bot to your own test server with permission to View Channel, Send Messages, Read Message History, and Attach Files.

## 2. Find IDs
Enable Developer Mode in Discord settings. Copy:
- Your user ID → `OWNER_ID`
- Your private test channel ID → `TEST_CHANNEL_ID`

## 3. Upload to GitHub
Create a new GitHub repository and upload all files from this folder. Do not upload your token or a `.env` file.

## 4. Deploy on Railway
1. Create a Railway project and deploy from your GitHub repository.
2. In the service's Variables tab, add:
   - `DISCORD_TOKEN` = your bot token
   - `OWNER_ID` = your Discord user ID (numbers only)
   - `TEST_CHANNEL_ID` = your private test channel ID (numbers only)
   - `PREFIX` = `!` (optional)
3. Railway should detect the `Procfile`. If needed, set the start command to `python bot.py`.
4. Deploy and check the logs for `Logged in as ...`.

## Commands
- `!send 3 2 Hello` — sends 3 test messages, 2 seconds apart
- `!stop` — stops an active test send
- `!prefix ?` — changes the command prefix to `?`
- Attach one image and use `!image` — sends that image once
- Reply to a message with `!reply Your reply` — replies once to that message

Commands work only for the configured owner in the configured test channel. Do not use the bot for unsolicited bulk messaging.
