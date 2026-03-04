# Docent

The in-house media critic for TEN TRILLION DECIBELS. React to any message with 🧐 and Docent will deliver a confident, completely uninformed critique of whatever was shared.

Docent has never actually looked at, read, or watched anything. Docent is bluffing. Docent is proud of this.

## Features

- **Uninformed Critique**: Delivers vague, impressive-sounding critical analysis of content it has not seen
- **Triggered by 🧐 reactions**: User-invoked, not always-on
- **Media-aware bluffing**: Detects whether the message contains images, video, audio, links, or text — then confidently critiques the wrong medium
- **30-second cooldown** per channel to prevent spam
- **"Barred from Gallery" role**: Users with this role cannot invoke the bot (their reactions are removed)
- **Backs off** from serious/emotional topics
- **Stream Clip Logging**: Use `!clip` to timestamp moments during streams (with condescension)

## Critique Examples

Someone shares a photo:
> "The narrative pacing here is commendable, though the second act loses momentum. Not entirely without merit."

Someone shares a concert review:
> "The brushwork is adequate, reminiscent of the early Antwerp Kinetic school, though I question the color palette in the third movement."

Someone shares a video link:
> "Having reviewed the manuscript, I find the typographical choices bold if not somewhat derivative of Fontaine's 1994 Düsseldorf period."

## Clip Feature

During streams, anyone can use `!clip` to log a timestamp:

```
!clip Sick transition into the Volpe set
```

Or just `!clip` with no description (Docent will lecture you about editorial standards).

### Stream Control

Users with the authorized role can control stream timing:

- `!streamstart` — Begin tracking clip timestamps
- `!streamstart 20:04:56` — Set start time to specific UTC time (for recovery)
- `!brb` — Announce streamer stepped away
- `!streamend` — Stop tracking and clear timer

### Testing Clips

Users with the authorized role can use `!cliptest` to test the clip feature with a fake 1-hour timestamp and `[TEST]` prefix.

## Setup

### 1. Create a Discord Bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Click "New Application" → name it "Docent"
3. Go to "Bot" tab → "Add Bot"
4. Enable these Privileged Gateway Intents:
   - MESSAGE CONTENT INTENT
   - SERVER MEMBERS INTENT
5. Copy the bot token

### 2. Invite the Bot to Your Server

1. Go to "OAuth2" → "URL Generator"
2. Select scopes: `bot`
3. Select permissions:
   - Read Messages/View Channels
   - Send Messages
   - Read Message History
   - Manage Messages (needed to remove reactions from barred users)
   - Add Reactions (needed for clip confirmations)
4. Copy the generated URL and open it to invite the bot

### 3. Get an Anthropic API Key

1. Go to [console.anthropic.com](https://console.anthropic.com)
2. Create an API key

### 4. Create the "Barred from Gallery" Role (Optional)

1. Create a role named exactly "Barred from Gallery"
2. Users with this role cannot summon Docent

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `DISCORD_TOKEN` | Yes | Your Discord bot token |
| `ANTHROPIC_API_KEY` | Yes | Your Anthropic API key |
| `STREAMER_NAME` | No | Display name of the streamer (default: "the streamer") |
| `CLIP_CHANNEL_ID` | No | Channel ID where clip logs should be posted |
| `LIVE_ALERTS_CHANNEL_ID` | No | Channel ID to watch for clip announcements |
| `CLIP_ANNOUNCEMENT_TRIGGER` | No | Text that triggers clip announcement handling |
| `CLIP_TEST_ROLE_ID` | No | Role ID that can use !cliptest |
| `STREAM_CONTROL_ROLE_ID` | No | Role ID that can use !streamstart, !streamend, !brb |
| `EXTRA_CONDESCENDING_ROLE_IDS` | No | Comma-separated role IDs that get lectured extra hard for lazy clips |

## Running Locally

```bash
pip install -r requirements.txt
export DISCORD_TOKEN="your-token"
export ANTHROPIC_API_KEY="your-key"
python bot.py
```

## Deploying to Railway

1. Push to GitHub
2. Go to [railway.app](https://railway.app) → "New Project" → "Deploy from GitHub repo"
3. Add environment variables in the Variables tab
4. Railway auto-deploys and keeps the bot running

Railway's free tier provides $5/month in credits, plenty for a low-traffic bot.

## Customization

- Edit `SYSTEM_PROMPT` in `bot.py` to adjust the critique personality
- Edit `CLIP_SYSTEM_PROMPT` to adjust clip logging personality
- Change `COOLDOWN_SECONDS` to adjust rate limiting
- Change `DOCENT_EMOJI` if you want a different trigger (default: 🧐)
- Change `BARRED_ROLE_NAME` to use a different exclusion role name
- Change `MAX_STREAM_AGE_HOURS` to adjust clip validity window (default: 12 hours)

## Providing Informed Critique Since Never
