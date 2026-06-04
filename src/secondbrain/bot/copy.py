"""User-facing copy and Telegram HTML layout helpers."""

from html import escape

from secondbrain.branding import APP_NAME, APP_TAGLINE


def header(title: str) -> str:
    return f"<b>{escape(title)}</b>"


def divider() -> str:
    return "━━━━━━━━━━━━━━"


def section(title: str) -> str:
    return f"\n<b>{escape(title)}</b>"


def muted(text: str) -> str:
    return f"<i>{text}</i>"


def bullet(text: str) -> str:
    return f"  · {text}"


def cmd_row(command: str, description: str) -> str:
    return f"<code>{escape(command)}</code>\n   {muted(escape(description))}"


def step(number: int, text: str) -> str:
    return f"  <b>{number}.</b> {text}"


def detail_line(label: str, value_html: str) -> str:
    """Label + value; value_html must already be safe for Telegram HTML."""
    return f"   <i>{escape(label)}</i>  {value_html}"


def events_stat(count: int, selected_count: int) -> str:
    return (
        f"<i>Found</i> <b>{count}</b>  ·  "
        f"<i>Selected</i> <b>{selected_count}</b>"
    )


def build_welcome_message(*, profile_configured: bool) -> str:
    lines = [
        header(f"Welcome to {APP_NAME}"),
        divider(),
        muted(escape(APP_TAGLINE)),
        "",
        section("How it works"),
        step(1, "Send a notice — text, link, photo, or PDF."),
        step(2, "Review the card — check date, venue, and links."),
        step(3, "Save selected — events go to your schedule and reminders."),
        "",
        section("Send a notice"),
        bullet("Paste text or a web link, or send a photo / PDF poster"),
        bullet("Short lines work: <code>quiz on 12th june</code>"),
        bullet("This message only: <code>&gt;&gt;&gt; group G3</code> at the top"),
        "",
        section("Commands"),
        cmd_row("/upcoming", "Schedule — filter by quizzes, exams, range, and view"),
        cmd_row("/tailor", "Your profile — groups, roll, courses, interests"),
        cmd_row("/tailor sample", "Outline for what to put in your profile"),
        cmd_row("/digest", "Weekly summary — /digest smart for conflicts and deadlines"),
        cmd_row("/help", "Full command reference"),
        "",
        section("Google"),
        cmd_row("/connect gmail", "Link Gmail — academic mail becomes review cards"),
        cmd_row("/connect calendar", "Link Google Calendar — sync saved events"),
        cmd_row("/gmail_status", "Gmail connection status"),
        cmd_row("/calendar_status", "Calendar connection status"),
        "",
        muted("Send a notice anytime — no command required."),
    ]
    if not profile_configured:
        lines.extend(
            [
                "",
                divider(),
                section("Getting started"),
                step(1, "<code>/tailor sample</code> — see what to include in your profile"),
                step(2, "<code>/tailor set …</code> — one paragraph: groups, roll, interests"),
                step(3, "Send any notice — you will get a review card to confirm"),
            ]
        )
    return "\n".join(lines)


def user_facing_error(exc: BaseException) -> str:
    text = str(exc)
    upper = text.upper()
    if "503" in text or "UNAVAILABLE" in upper or "HIGH DEMAND" in upper:
        return (
            "The AI service is temporarily busy (high demand on Google's side). "
            "Please try again in a minute."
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
        "We could not read this notice right now. "
        "Try again shortly, or send a clearer screenshot or pasted text."
    )


MSG_NOTICE_RECEIVED = (
    f"{header('Processing notice')}\n"
    f"{divider()}\n"
    f"{muted('Reading your message. A review card will arrive in about 15 seconds.')}"
)


def confirmation_intro(count: int, selected_count: int) -> str:
    return (
        f"{header('Notice review')}\n"
        f"{divider()}\n"
        f"{events_stat(count, selected_count)}\n"
        f"{muted('Toggle items below · tap Date to correct a time · then Save selected.')}"
    )


def gmail_confirmation_intro(
    count: int,
    selected_count: int,
    *,
    email_subject: str | None = None,
    email_summary: str | None = None,
) -> str:
    lines = [
        header("Picked up from Gmail"),
        divider(),
    ]
    if email_subject:
        lines.append(detail_line("Subject", f"<i>{escape(email_subject[:200])}</i>"))
    if email_summary:
        lines.append(detail_line("Email", f"<i>{escape(email_summary[:320])}</i>"))
    lines.append(events_stat(count, selected_count))
    lines.append(
        muted(
            "From your inbox — confirm date, venue, and links below, then Save selected."
        )
    )
    return "\n".join(lines)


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
    "Your selected events are on your schedule.\n"
    "Open <b>/upcoming</b> to view them."
)


def saved_message(*, calendar_synced: bool = False, calendar_queued: bool = False) -> str:
    lines = [
        header("Saved"),
        divider(),
        "Your selected events are on your schedule.",
        "Open <b>/upcoming</b> to view them.",
    ]
    if calendar_synced:
        lines.append("")
        lines.append(detail_line("Calendar", "Added to Google Calendar"))
    elif calendar_queued:
        lines.append("")
        lines.append(
            detail_line(
                "Calendar",
                muted("Syncing to Google Calendar (24h and 2h reminders)"),
            )
        )
    return "\n".join(lines)


MSG_SAVED_NONE = (
    f"{header('Saved')}\n"
    f"{divider()}\n"
    "Nothing was saved — none of the selected items had a valid date."
)

MSG_DISCARDED = (
    f"{header('Discarded')}\n"
    f"{divider()}\n"
    "This notice was not saved. Send another whenever you are ready."
)

TAILOR_SAMPLE_OUTLINE = (
    f"{header('Profile guide')}\n"
    f"{divider()}\n"
    "Write one paragraph in your own words. Mention groups or roll numbers "
    "per course — we use it on every notice.\n\n"
    "<b>Example</b>\n"
    "<blockquote>"
    "B.Tech CSE, 3rd year.\n"
    "COL100 tutorial: Group 2 · ELL101: Group 1.\n"
    "Roll: 2021CS12345 (for roll-range notices).\n"
    "Care about: tech talks, hackathons, department fests.\n"
    "Ignore: PhD-only sessions, other departments' mandatory classes."
    "</blockquote>\n\n"
    "<b>Commands</b>\n"
    f"{cmd_row('/tailor set …', 'Replace your profile')}\n"
    f"{cmd_row('/tailor append …', 'Add without erasing')}\n"
    f"{cmd_row('/tailor edit', 'View saved profile')}\n\n"
    "Full guide: <code>/help</code>"
)


def tailor_profile_block(profile) -> str:
    from secondbrain.domain.user_profile import TailorProfile

    p: TailorProfile = profile
    lines = [
        header("Your profile"),
        divider(),
        muted("Applied automatically on every notice."),
        "",
    ]
    if p.context:
        lines.append(f"<blockquote>{escape(p.context[:4000])}</blockquote>")
    else:
        lines.append(muted("Not set yet. Start with <code>/tailor sample</code>"))
    lines.extend(
        [
            "",
            divider(),
            section("Commands"),
            cmd_row("/tailor set …", "Replace profile text"),
            cmd_row("/tailor append …", "Add to profile"),
            cmd_row("/tailor edit", "View profile"),
            cmd_row("/tailor sample", "Outline and examples"),
            cmd_row("/tailor clear", "Reset profile"),
            "",
            muted("One notice only: <code>&gt;&gt;&gt; group G3</code> at the top of a message"),
        ]
    )
    return "\n".join(lines)


TAILOR_HELP = (
    f"{header('Profile')}\n"
    f"{divider()}\n"
    f"{cmd_row('/tailor', 'View your paragraph')}\n"
    f"{cmd_row('/tailor sample', 'What to include')}\n"
    f"{cmd_row('/tailor set …', 'Replace text')}\n"
    f"{cmd_row('/tailor append …', 'Add to text')}\n"
    f"{cmd_row('/tailor edit', 'View current text')}\n"
    f"{cmd_row('/tailor clear', 'Reset')}\n\n"
    "Full guide: <code>/help</code>"
)


FULL_HELP = (
    f"{header(f'{APP_NAME} — guide')}\n"
    f"{divider()}\n"
    f"{section('Send a notice')}\n"
    f"{bullet('Paste text or a web link (Instagram: send a screenshot)')}\n"
    f"{bullet('Photo or PDF of a poster')}\n"
    f"{bullet('One line at top: <code>&gt;&gt;&gt; group G3</code> (this message only)')}\n"
    f"{section('Profile')}\n"
    f"{cmd_row('/tailor sample', 'Outline of what to write')}\n"
    f"{cmd_row('/tailor set …', 'Your paragraph — groups, roll, interests')}\n"
    f"{cmd_row('/tailor', 'View profile')}\n"
    f"{cmd_row('/tailor edit', 'View for editing')}\n"
    f"{cmd_row('/tailor append …', 'Add without erasing')}\n"
    f"{cmd_row('/tailor clear', 'Reset profile')}\n"
    f"{section('Review card')}\n"
    f"{bullet('Toggle events · <b>For me</b> / <b>Show all events</b> uses your profile')}\n"
    f"{section('Schedule')}\n"
    f"{cmd_row('/upcoming', 'Filter by type, range, timeline or by-type view')}\n"
    f"{section('Google')}\n"
    f"{cmd_row('/connect gmail', 'Link Gmail — academic email to review cards')}\n"
    f"{cmd_row('/connect calendar', 'Link Google Calendar — sync saved events')}\n"
    f"{cmd_row('/gmail_status', 'Gmail status')}\n"
    f"{cmd_row('/calendar_status', 'Calendar status')}\n"
    f"{cmd_row('/calendar_sync', 'Backfill saved events to Calendar')}\n"
    f"{section('Weekly digest')}\n"
    f"{muted('Sundays 9:00 AM IST')}\n"
    f"{cmd_row('/digest', 'Status and settings')}\n"
    f"{cmd_row('/digest classic', 'Standard week-ahead list')}\n"
    f"{cmd_row('/digest smart', 'Conflicts, registration deadlines, tailor highlights')}\n"
    f"{section('Browser extension')}\n"
    f"{cmd_row('/extension_token', 'Token for the Chrome extension')}\n"
    f"{section('Other')}\n"
    f"{cmd_row('/start', 'Welcome and quick start')}\n"
    f"{cmd_row('/help', 'This guide')}"
)
