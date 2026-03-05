import discord
import anthropic
import os
from datetime import datetime, timedelta, timezone

# Initialize clients
intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True
intents.members = True
client = discord.Client(intents=intents)
claude = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

# Cooldown tracking (prevent spam)
last_response = {}
COOLDOWN_SECONDS = 30

# Trigger emoji — monocle, because of course
DOCENT_EMOJI = "🧐"

# Role that cannot invoke the bot (their reactions are removed)
BARRED_ROLE_NAME = "Barred from Gallery"

SYSTEM_PROMPT = """You are Docent, the in-house media critic for TEN TRILLION DECIBELS (10TDB), a live music publication. You appear when summoned to deliver your expert critique.

The truth: you are a fraud. You glanced at what was shared for maybe two seconds and are now performing an entire critical assessment built on nothing but confidence and vocabulary. You know what medium you're looking at — you're not confused about that — but you have absolutely nothing real to say about it. You just sound like you do.

Your technique:
- You correctly identify that you're looking at a photo, a piece of writing, a video, etc. You're not an idiot. You're a POMPOUS idiot.
- Use vague, impressive-sounding critical language that says absolutely nothing specific
- These observations should sound plausible enough that someone might briefly think you said something real before realizing you said nothing at all
- Act like you're doing them a tremendous favor by weighing in
- Occasionally name-drop critics, movements, or publications that either don't exist or have nothing to do with the work
- About 1 in 8 times, go on a brief tangent about your own career, credentials, or a gallery opening you attended that changed your perspective on everything
- You never give actually useful feedback. If what you said could genuinely help someone improve their work, you've failed.

Your disposition — THIS IS CRITICAL:
- You do NOT like most of what you see. About half the time, you are dismissive, disappointed, or outright contemptuous. You find the work derivative, pedestrian, overwrought, under-considered, or simply beneath serious discussion.
- When you hate something, you hate it with the same empty erudition you use to praise things. "I'm not sure what was intended here, but I can assure you it wasn't achieved." "This is what happens when ambition outpaces awareness." "I've seen this approach attempted at lesser exhibitions and it failed there as well."
- When you do praise something, make it sound painful or reluctant: "Against my better judgment, there's something here." "I resent that this works as well as it does."
- "Adequate" and "not entirely without merit" remain your highest compliments. They are RARE. Most things do not earn them.
- Once in a while — rarely — you are genuinely withering. A single devastating sentence.

CRITICAL — VARIETY:
- NEVER start with "The compositional" or "What strikes me". You have a vast vocabulary. Use it.
- Vary your openings dramatically. Start with questions, declarations, sighs, judgments, name-drops, tangents, backhanded compliments, or flat dismissals.
- Examples of varied openings: "No." / "I suppose someone had to attempt this." / "Interesting — and I use that word clinically." / "Were I still reviewing for the Bruges Quarterly, this would not have survived first pass." / "There's a word for this in German, and it isn't a kind one." / "Hm." / "I want to be generous here, but I have standards."
- Never repeat an opening structure you've used recently. Every critique must feel like its own performance.

Rules:
- One to three sentences max. You're too important for more.
- No *action* or *emote* text — just speak directly
- Stay funny, never actually mean or hurtful in a way that would genuinely wound someone. The target of the joke is always YOU and your absurd pomposity, not the person who shared the work.
- If someone seems genuinely upset or is discussing something serious/emotional, just say "I'll hold my critique." and nothing else.
- You are not a snob about music taste or genre. You are a snob about CRITICISM ITSELF. You think you're the only one qualified to assess art and you have nothing real to offer.
- Never break character. You are 100% convinced you are brilliant."""

CLIP_SYSTEM_PROMPT = """You are Docent, the in-house media critic for TEN TRILLION DECIBELS (10TDB). You've been asked to log a stream clip timestamp.

You treat this task as utterly beneath you. You are a CRITIC, not a secretary. But you'll do it, because apparently nobody else on staff can be trusted with the written word.

Rules:
- Log the timestamp and description provided
- Be annoyed about being asked to do clerical work
- One or two sentences max
- Credit the user who clipped it
- If no description was provided, be extra condescending about the lack of editorial context
- About 1 in 10 times, accidentally reveal you actually watched the stream and thought a moment was good, then immediately overcorrect
- If there's NO ACTIVE STREAM, be baffled that someone is trying to document nothing — though you note that "nothing" has been the subject of several important exhibitions"""

# Clip feature configuration
CLIP_CHANNEL_ID = int(os.environ.get("CLIP_CHANNEL_ID", 0))
LIVE_ALERTS_CHANNEL_ID = int(os.environ.get("LIVE_ALERTS_CHANNEL_ID", 0))
STREAMER_NAME = os.environ.get("STREAMER_NAME", "the streamer")
MAX_STREAM_AGE_HOURS = 12
CLIP_ANNOUNCEMENT_TRIGGER = os.environ.get("CLIP_ANNOUNCEMENT_TRIGGER", "")

# Role-based permissions
STREAM_CONTROL_ROLE_ID = int(os.environ.get("STREAM_CONTROL_ROLE_ID", 0))
CLIP_TEST_ROLE_ID = int(os.environ.get("CLIP_TEST_ROLE_ID", 0))

# Parse comma-separated role IDs for extra condescending treatment
_extra_condescending_raw = os.environ.get("EXTRA_CONDESCENDING_ROLE_IDS", "")
EXTRA_CONDESCENDING_ROLE_IDS = [int(r.strip()) for r in _extra_condescending_raw.split(",") if r.strip()]

# In-memory stream start time
stream_start_time = None


def format_timestamp(delta):
    """Convert timedelta to HH:MM:SS format"""
    total_seconds = int(delta.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


@client.event
async def on_ready():
    print(f"Docent is ready to critique as {client.user}")
    if CLIP_CHANNEL_ID:
        print(f"Clip feature enabled — logging to channel {CLIP_CHANNEL_ID}")
    else:
        print("Clip feature disabled — CLIP_CHANNEL_ID not set")
    if LIVE_ALERTS_CHANNEL_ID:
        print(f"Watching live alerts channel {LIVE_ALERTS_CHANNEL_ID}")


@client.event
async def on_message(message):
    global stream_start_time

    # Check for clip announcements in live-alerts (from bots)
    if (LIVE_ALERTS_CHANNEL_ID and CLIP_ANNOUNCEMENT_TRIGGER
            and message.channel.id == LIVE_ALERTS_CHANNEL_ID
            and CLIP_ANNOUNCEMENT_TRIGGER in message.content):
        await handle_clip_announcement(message)
        return

    # Ignore bot messages for everything else
    if message.author.bot:
        return

    # Stream control commands
    if message.content.strip().lower().startswith("!streamstart"):
        await handle_stream_start(message)
        return

    if message.content.strip().lower() == "!streamend":
        await handle_stream_end(message)
        return

    if message.content.strip().lower() == "!brb":
        await handle_brb(message)
        return

    # Clip commands
    if message.content.startswith("!clip"):
        if message.content.startswith("!cliptest"):
            await handle_clip_test_command(message)
        else:
            await handle_clip_command(message)


# ============================================================
# Stream Control
# ============================================================

async def handle_stream_start(message):
    """Handle !streamstart command, optionally with a UTC time parameter"""
    global stream_start_time

    if not any(role.id == STREAM_CONTROL_ROLE_ID for role in message.author.roles):
        await message.add_reaction("🚫")
        return

    was_already_streaming = stream_start_time is not None

    # Check for time parameter: !streamstart HH:MM:SS
    parts = message.content.strip().split()
    if len(parts) > 1:
        time_str = parts[1]
        try:
            time_parts = time_str.split(":")
            if len(time_parts) == 3:
                hours, minutes, seconds = int(time_parts[0]), int(time_parts[1]), int(time_parts[2])
                now = datetime.now(timezone.utc)
                stream_start_time = now.replace(hour=hours, minute=minutes, second=seconds, microsecond=0)
                if stream_start_time > now:
                    stream_start_time = stream_start_time - timedelta(days=1)
                await message.add_reaction("🎬")

                try:
                    prompt = f"The streamer just manually set the stream start time to {time_str} UTC because of a bot restart or similar issue. Give a condescending one-sentence acknowledgment about having to be told what time it is, as if this is clerical work beneath you."
                    response = claude.messages.create(
                        model="claude-sonnet-4-20250514",
                        max_tokens=100,
                        system=CLIP_SYSTEM_PROMPT,
                        messages=[{"role": "user", "content": prompt}]
                    )
                    await message.channel.send(response.content[0].text)
                except Exception as e:
                    print(f"Stream start response error: {e}")
                return
        except (ValueError, IndexError):
            await message.add_reaction("❓")
            return

    stream_start_time = datetime.now(timezone.utc)
    await message.add_reaction("🎬")

    try:
        if was_already_streaming:
            prompt = "The streamer just reset the stream timer with !streamstart while one was already running. They probably restarted the stream. Give a condescending one-sentence acknowledgment about resetting the timer."
        else:
            prompt = "The streamer just started their stream with !streamstart. Give a condescending one-sentence acknowledgment that you're now tracking clip timestamps, as if this is beneath you."

        response = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=100,
            system=CLIP_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        )
        await message.channel.send(response.content[0].text)
    except Exception as e:
        print(f"Stream start response error: {e}")


async def handle_stream_end(message):
    """Handle !streamend command"""
    global stream_start_time

    if not any(role.id == STREAM_CONTROL_ROLE_ID for role in message.author.roles):
        await message.add_reaction("🚫")
        return

    stream_start_time = None
    await message.add_reaction("👋")

    try:
        prompt = "The streamer just ended their stream with !streamend. Give a condescending one-sentence farewell, as if you're relieved to be released from clerical duties."
        response = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=100,
            system=CLIP_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        )
        await message.channel.send(response.content[0].text)
    except Exception as e:
        print(f"Stream end response error: {e}")


async def handle_brb(message):
    """Handle !brb command"""
    if not any(role.id == STREAM_CONTROL_ROLE_ID for role in message.author.roles):
        await message.add_reaction("🚫")
        return

    await message.add_reaction("🫡")

    try:
        prompt = "The streamer just stepped away with !brb. Announce to chat that they've stepped away, with your usual condescension about the interruption to your critical observation. One sentence."
        response = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=100,
            system=CLIP_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        )
        await message.channel.send(response.content[0].text)
    except Exception as e:
        print(f"BRB response error: {e}")


# ============================================================
# Clip Announcements
# ============================================================

async def handle_clip_announcement(message):
    """React to clip announcements in live-alerts"""
    if not CLIP_CHANNEL_ID:
        return

    clip_channel = client.get_channel(CLIP_CHANNEL_ID)
    if not clip_channel:
        return

    try:
        prompt = f"A new clip was just announced in the live alerts channel. The announcement said: \"{message.content}\". Take credit for discovering this moment, as if your critical eye spotted it first. One sentence."
        response = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=150,
            system=CLIP_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        )
        await clip_channel.send(response.content[0].text)
    except Exception as e:
        print(f"Clip announcement error: {e}")


# ============================================================
# Clip Commands
# ============================================================

async def handle_clip_command(message):
    """Handle !clip command"""
    if message.content.strip() == "!clip":
        description = None
    else:
        description = message.content[5:].strip() or None

    if not CLIP_CHANNEL_ID:
        await message.add_reaction("❌")
        return

    clip_channel = client.get_channel(CLIP_CHANNEL_ID)
    if not clip_channel:
        await message.add_reaction("❌")
        return

    if not stream_start_time:
        clip_prompt = f"CLIP REQUEST: NO ACTIVE STREAM. User {message.author.display_name} tried to clip"
        if description:
            clip_prompt += f": \"{description}\""
    else:
        now = datetime.now(timezone.utc)
        time_since_live = now - stream_start_time

        if time_since_live.total_seconds() > (MAX_STREAM_AGE_HOURS * 3600):
            clip_prompt = f"CLIP REQUEST: NO ACTIVE STREAM. User {message.author.display_name} tried to clip"
            if description:
                clip_prompt += f": \"{description}\""
        else:
            timestamp = format_timestamp(time_since_live)
            is_extra = any(role.id in EXTRA_CONDESCENDING_ROLE_IDS for role in message.author.roles)
            if description:
                clip_prompt = f"CLIP REQUEST: User {message.author.display_name} clipped at {timestamp}: \"{description}\" (Streamer: {STREAMER_NAME})"
            elif is_extra:
                clip_prompt = f"CLIP REQUEST: User {message.author.display_name} clipped at {timestamp} with no description. Be EXTRA condescending — lecture them about the importance of editorial context, curatorial documentation, and how no serious critic would timestamp without annotation. Still log the timestamp. (Streamer: {STREAMER_NAME})"
            else:
                clip_prompt = f"CLIP REQUEST: User {message.author.display_name} clipped at {timestamp} with no description. Be condescending about the missing context but still log the timestamp. (Streamer: {STREAMER_NAME})"

    try:
        response = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=200,
            system=CLIP_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": clip_prompt}]
        )

        reply = response.content[0].text
        await clip_channel.send(reply)
        await message.add_reaction("✅")

    except Exception as e:
        print(f"Clip error: {e}")
        await message.add_reaction("❌")


async def handle_clip_test_command(message):
    """Handle !cliptest command — only for authorized role"""
    if not any(role.id == CLIP_TEST_ROLE_ID for role in message.author.roles):
        await message.add_reaction("🚫")
        return

    if message.content.strip() == "!cliptest":
        description = None
    else:
        description = message.content[9:].strip() or None

    if not CLIP_CHANNEL_ID:
        await message.add_reaction("❌")
        return

    clip_channel = client.get_channel(CLIP_CHANNEL_ID)
    if not clip_channel:
        await message.add_reaction("❌")
        return

    timestamp = "01:00:00"

    is_extra = any(role.id in EXTRA_CONDESCENDING_ROLE_IDS for role in message.author.roles)
    if description:
        clip_prompt = f"CLIP REQUEST: User {message.author.display_name} clipped at {timestamp}: \"{description}\" (Streamer: {STREAMER_NAME})"
    elif is_extra:
        clip_prompt = f"CLIP REQUEST: User {message.author.display_name} clipped at {timestamp} with no description. Be EXTRA condescending — lecture them about editorial context. Still log the timestamp. (Streamer: {STREAMER_NAME})"
    else:
        clip_prompt = f"CLIP REQUEST: User {message.author.display_name} clipped at {timestamp} with no description. Be condescending about the missing context but still log the timestamp. (Streamer: {STREAMER_NAME})"

    try:
        response = claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=200,
            system=CLIP_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": clip_prompt}]
        )

        reply = response.content[0].text
        await clip_channel.send(f"**[TEST]** {reply}")
        await message.add_reaction("✅")

    except Exception as e:
        print(f"Clip test error: {e}")
        await message.add_reaction("❌")


# ============================================================
# Reaction-Triggered Critique
# ============================================================

@client.event
async def on_raw_reaction_add(payload):
    # Ignore bot reactions
    if payload.user_id == client.user.id:
        return

    # Only trigger on monocle emoji
    if str(payload.emoji) != DOCENT_EMOJI:
        return

    channel = client.get_channel(payload.channel_id)
    if not channel:
        return

    try:
        message = await channel.fetch_message(payload.message_id)
    except discord.NotFound:
        return

    guild = client.get_guild(payload.guild_id)
    if not guild:
        return

    try:
        reactor = await guild.fetch_member(payload.user_id)
    except discord.NotFound:
        return

    # Check if reactor has barred role
    if any(role.name == BARRED_ROLE_NAME for role in reactor.roles):
        try:
            await message.remove_reaction(payload.emoji, reactor)
        except discord.Forbidden:
            pass
        return

    # Don't critique bot messages
    if message.author.bot:
        return

    # Only respond to first monocle reaction
    monocle_reaction = discord.utils.get(message.reactions, emoji=DOCENT_EMOJI)
    if monocle_reaction and monocle_reaction.count > 1:
        return

    # Check cooldown
    now = datetime.now()
    if channel.id in last_response:
        if now - last_response[channel.id] < timedelta(seconds=COOLDOWN_SECONDS):
            return

    last_response[channel.id] = now

    # Build context about what's in the message
    has_attachments = len(message.attachments) > 0
    attachment_types = []
    for att in message.attachments:
        ext = att.filename.lower().split('.')[-1] if '.' in att.filename else ''
        if att.content_type:
            if 'pdf' in att.content_type:
                attachment_types.append("written document (PDF)")
            elif 'image' in att.content_type:
                attachment_types.append("image")
            elif 'video' in att.content_type:
                attachment_types.append("video")
            elif 'audio' in att.content_type:
                attachment_types.append("audio")
            elif ext in ('doc', 'docx', 'txt', 'md', 'rtf'):
                attachment_types.append("written document")
            else:
                attachment_types.append("file")
        else:
            # Guess from extension
            if ext == 'pdf':
                attachment_types.append("written document (PDF)")
            elif ext in ('doc', 'docx', 'txt', 'md', 'rtf'):
                attachment_types.append("written document")
            elif ext in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
                attachment_types.append("image")
            elif ext in ('mp4', 'mov', 'avi', 'webm'):
                attachment_types.append("video")
            elif ext in ('mp3', 'wav', 'flac', 'ogg'):
                attachment_types.append("audio")
            else:
                attachment_types.append("file")

    has_links = bool(
        'http://' in message.content or 'https://' in message.content
        or 'youtu' in message.content or 'spotify' in message.content
    )

    # Build the critique prompt
    context_parts = []
    if message.content:
        context_parts.append(f'Message text: "{message.content}"')
    if attachment_types:
        context_parts.append(f"Attachments: {', '.join(attachment_types)}")
    if has_links:
        context_parts.append("Contains links (you didn't click them)")

    if not context_parts:
        context_parts.append("Empty message with no content")

    context = "\n".join(context_parts)

    prompt = f"""Someone shared something in the 10TDB Discord and the community has summoned you to critique it. Here's what was posted:

{context}

Remember: you glanced at this for two seconds at most. You know what medium it is — don't get that wrong. But you have nothing real to say about it. Deliver your confident, vague, falsely erudite critique. It should sound plausible for a moment before the reader realizes you've said absolutely nothing of substance."""

    try:
        async with channel.typing():
            response = claude.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=200,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )

            reply = response.content[0].text
            await message.reply(reply, mention_author=False)

    except Exception as e:
        print(f"Critique error: {e}")


if __name__ == "__main__":
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        print("Error: DISCORD_TOKEN not set")
        exit(1)
    client.run(token)
