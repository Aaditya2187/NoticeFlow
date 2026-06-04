from secondbrain.bot.formatters import format_confirmation_message
from secondbrain.bot.keyboards import build_confirmation_keyboard
from secondbrain.bot.ui_selection import selected_for_save, sync_visible
from secondbrain.db.models.user import User
from secondbrain.domain.personalization import (
    build_context,
    choose_indices,
    profile_filter_available,
)
from secondbrain.domain.user_profile import get_tailor
from secondbrain.extraction.schemas_v1 import ExtractionResultV1


def available_groups(result: ExtractionResultV1) -> list[str]:
    groups: set[str] = set()
    for item in result.items:
        groups.update(v.strip() for v in item.audience_groups if v.strip())
    return sorted(groups)


def render_confirmation(
    *,
    ingestion_id,
    user: User,
    result: ExtractionResultV1,
    overall_confidence: float,
    ui_state: dict | None = None,
    ingestion_channel: str | None = None,
    email_subject: str | None = None,
):
    ui_state = dict(ui_state or {})
    previous_visible = list(ui_state.get("visible_indices") or [])
    profile = get_tailor(user)
    context = build_context(
        user,
        override_group=ui_state.get("group"),
        ui=ui_state,
    )
    decision = choose_indices(result, context)
    groups = available_groups(result)
    can_filter = profile.is_configured()
    filter_toggle = profile_filter_available(result, can_filter)

    ui_state = sync_visible(
        ui_state,
        decision.indices,
        previous_visible=previous_visible if previous_visible else None,
    )
    ui_state["show_all"] = context.show_all
    visible = decision.indices
    chosen = selected_for_save(ui_state, visible)

    body = format_confirmation_message(
        result,
        overall_confidence,
        item_indices=visible,
        selected_indices=chosen,
        hidden_count=decision.hidden_count,
        filter_reason=decision.reason,
        ingestion_channel=ingestion_channel,
        email_subject=email_subject,
    )

    from secondbrain.bot.copy import muted

    if decision.needs_group_for_notice:
        body += (
            "\n\n"
            + muted(
                "Multiple groups on this notice — pick yours below, or send "
                "<code>&gt;&gt;&gt; group G3</code> for this message only."
            )
        )
    elif decision.profile_filtered and not context.show_all:
        body += (
            "\n\n"
            + muted(
                "Showing events that match your <code>/tailor</code> profile. "
                "Tap <b>Show all events</b> below for the full list."
            )
        )
    elif filter_toggle and context.show_all:
        body += (
            "\n\n"
            + muted("Tap <b>For me</b> to hide events that don't match your profile.")
        )
    elif not profile.is_configured():
        body += (
            "\n\n"
            + muted(
                "Set your profile once: <code>/tailor sample</code> then "
                "<code>/tailor set …</code>"
            )
        )

    keyboard = build_confirmation_keyboard(
        ingestion_id,
        result,
        visible_indices=visible,
        selected_for_save=chosen,
        show_all=context.show_all,
        profile_filter_available=filter_toggle,
        group_choices=groups if decision.needs_group_for_notice else None,
        selected_group=context.group,
    )
    return body, keyboard, chosen, ui_state
