"""User-facing copy — consistent, professional tone."""

from html import escape

from secondbrain.branding import APP_NAME


def header(title: str) -> str:
    return f"◆ <b>{escape(title)}</b>"


def divider() -> str:
    return "────────────────"


def user_facing_error(exc: BaseException) -> str:
    text = str(exc)
    upper = text.upper()
    if "503" in text or "UNAVAILABLE" in upper or "HIGH DEMAND" in upper:
        return (
            "The AI service is temporarily busy (high demand on Google's side). "
            "This is not a problem with your bot setup. Please try again in a minute."
        )
    if "429" in text or "RESOURCE_EXHAUSTED" in upper or "QUOTA" in upper:
        return (
            "Your Gemini API quota is exhausted for this project. "
            "Check usage in Google AI Studio or wait for the limit to reset."
        )
    if "GEMINI_API_KEY" in text:
        return "Gemini API key is not configured. Add GEMINI_API_KEY to your environment."
    if "PDF" in text:
        return text
    return (
        "We couldn't read this notice right now. "
        "Try again shortly, or send a clearer screenshot or pasted text."
    )


MSG_NOTICE_RECEIVED = (
    f"{header(APP_NAME)}\n"
    "Reading your notice. I'll send a review card in about 15 seconds."
)


def confirmation_intro(count: int, selected_count: int) -> str:
    return (
        f"{header('Notice review')}\n"
        f"{divider()}\n"
        f"<b>{count}</b> event{'s' if count != 1 else ''} found · "
        f"<b>{selected_count}</b> selected\n"
        "<i>Toggle rows below, tap 📅 Date to fix a wrong date, then Save selected.</i>"
    )


MSG_NO_EVENTS = (
    f"{header('Notice review')}\n"
    f"{divider()}\n"
    "No dated events were found in this notice.\n\n"
    "Try a clearer image, or add one line at the top:\n"
    "<code>&gt;&gt;&gt; group G3</code> if the notice is split by section."
)

MSG_SAVED = (
    f"{header('Saved')}\n"
    f"{divider()}\n"
    "Your selected events are on your schedule. "
    "Open <b>/upcoming</b> to view them."
)


def saved_message(*, calendar_synced: bool = False, calendar_queued: bool = False) -> str:
    lines = [
        f"{header('Saved')}",
        divider(),
        "Your selected events are on your schedule. Open <b>/upcoming</b> to view them.",
    ]
    if calendar_synced:
        lines.append("\n📅 Also added to your Google Calendar.")
    elif calendar_queued:
        lines.append(
            "\n📅 Syncing to Google Calendar (with 24h & 2h reminders) — check in a few seconds."
        )
    return "\n".join(lines)

MSG_SAVED_NONE = (
    f"{header('Saved')}\n"
    f"{divider()}\n"
    "Nothing was saved — none of the selected items had a valid date."
)

MSG_DISCARDED = (
    f"{header('Discarded')}\n"
    "This notice was not saved. Send another whenever you're ready."
)

TAILOR_SAMPLE_OUTLINE = (
    f"{header('What to put in /tailor')}\n"
    f"{divider()}\n"
    "Write one paragraph in your own words. You can mention different groups "
    "or roll numbers for different courses — we read it when processing each notice.\n\n"
    "<b>Example outline</b> (copy and edit):\n"
    "<blockquote>"
    "B.Tech CSE, 3rd year.\n"
    "COL100 tutorial: Group 2 · ELL101: Group 1.\n"
    "Roll: 2021CS12345 (for roll-range notices).\n"
    "Care about: tech talks, hackathons, department fests.\n"
    "Ignore: PhD-only sessions, other departments' mandatory classes."
    "</blockquote>\n\n"
    "<b>Set yours</b>\n"
    "<code>/tailor set …</code> — save (replaces previous text)\n"
    "<code>/tailor append …</code> — add without erasing\n"
    "<code>/tailor edit</code> — view what you saved\n\n"
    "All commands: <code>/help</code>"
)


def tailor_profile_block(profile) -> str:
    from secondbrain.domain.user_profile import TailorProfile

    p: TailorProfile = profile
    lines = [
        header("Your profile"),
        "<i>Used automatically on every notice — you don't repeat this each time.</i>",
        divider(),
        "",
    ]
    if p.context:
        lines.append(f"<blockquote>{escape(p.context[:4000])}</blockquote>")
    else:
        lines.append("<i>Not set yet.</i> See <code>/tailor sample</code>")
    lines.extend(
        [
            "",
            divider(),
            "<code>/tailor set …</code> — replace\n"
            "<code>/tailor append …</code> — add\n"
            "<code>/tailor edit</code> — view\n"
            "<code>/tailor sample</code> — outline\n"
            "<code>/tailor clear</code> — reset\n\n"
            "One notice only: <code>&gt;&gt;&gt; group G3</code> at the top of a message",
        ]
    )
    return "\n".join(lines)


TAILOR_HELP = (
    f"{header('Profile (/tailor)')}\n"
    f"{divider()}\n"
    "<code>/tailor</code> — view your paragraph\n"
    "<code>/tailor sample</code> — what to include\n"
    "<code>/tailor set …</code> — replace text\n"
    "<code>/tailor append …</code> — add to text\n"
    "<code>/tailor edit</code> — view current text\n"
    "<code>/tailor clear</code> — reset\n\n"
    "Full bot guide: <code>/help</code>"
)


FULL_HELP = (
    f"{header(f'{APP_NAME} — commands')}\n"
    f"{divider()}\n\n"
    "<b>Send a notice</b>\n"
    "• Paste text or a web link (not Instagram — send a screenshot instead)\n"
    "• Photo or PDF of a poster\n"
    "• Optional first line: <code>&gt;&gt;&gt; group G3</code> (this message only)\n\n"
    "<b>Profile (set once)</b>\n"
    "<code>/tailor sample</code> — outline of what to write\n"
    "<code>/tailor set …</code> — your paragraph (groups, roll, interests, etc.)\n"
    "<code>/tailor</code> — view · <code>/tailor edit</code> — view for editing\n"
    "<code>/tailor append …</code> — add without erasing\n"
    "<code>/tailor clear</code> — reset profile\n\n"
    "<b>Review card</b>\n"
    "After a notice: toggle events, then <b>For me</b> / <b>Show all events</b> "
    "to filter using your profile\n\n"
    "<b>Schedule</b>\n"
    "<code>/upcoming</code> — filter by type (quizzes, exams…), range, timeline or by-type view\n\n"
    "<b>Google (optional)</b>\n"
    "<code>/connect gmail</code> — read academic emails into the bot\n"
    "<code>/connect calendar</code> — sync saved events to Google Calendar\n"
    "<code>/calendar_status</code> · <code>/calendar_sync</code> — backfill to Calendar\n"
    "<code>/gmail_status</code>\n\n"
    "<b>Weekly digest</b> (Sundays 9:00 AM IST)\n"
    "<code>/digest</code> — status · <code>/digest classic</code> (default)\n"
    "<code>/digest smart</code> — 24h + conflicts + tailor + registration deadlines\n\n"
    "<b>Browser extension</b>\n"
    "<code>/extension_token</code> — token for local Chrome extension\n\n"
    "<b>Other</b>\n"
    "<code>/start</code> — welcome\n"
    "<code>/help</code> — this message"
)
