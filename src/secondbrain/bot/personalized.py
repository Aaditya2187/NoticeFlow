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
):
    ui_state = dict(ui_state or {})
    profile = get_tailor(user)
    context = build_context(
        user,
        override_group=ui_state.get("group"),
        show_all=bool(ui_state.get("show_all", True)),
    )
    decision = choose_indices(result, context)
    groups = available_groups(result)
    can_filter = profile.is_configured()

    ui_state = sync_visible(ui_state, decision.indices)
    visible = decision.indices
    chosen = selected_for_save(ui_state, visible)

    body = format_confirmation_message(
        result,
        overall_confidence,
        item_indices=visible,
        selected_indices=chosen,
        hidden_count=decision.hidden_count,
        filter_reason=decision.reason,
    )

    if decision.needs_group_for_notice:
        body += (
            "\n\n<i>This notice lists multiple groups. Choose yours below "
            "(this message only), or send </i><code>&gt;&gt;&gt; group G3</code>"
        )
    elif decision.profile_filtered and not context.show_all:
        body += (
            "\n\n<i>Showing events that match your </i><code>/tailor</code>"
            "<i> profile. Tap </i><b>Show all events</b><i> to see everything.</i>"
        )
    elif can_filter and context.show_all and profile_filter_available(result, True):
        body += (
            "\n\n<i>Tap </i><b>For me</b><i> below to filter using your "
            "</i><code>/tailor</code><i> profile.</i>"
        )
    elif not profile.is_configured():
        body += (
            "\n\n<i>Tip: <code>/tailor sample</code> then <code>/tailor set …</code> "
            "once — we'll highlight events that match you.</i>"
        )

    keyboard = build_confirmation_keyboard(
        ingestion_id,
        result,
        visible_indices=visible,
        selected_for_save=chosen,
        show_all=context.show_all,
        profile_filter_available=can_filter,
        group_choices=groups if decision.needs_group_for_notice else None,
        selected_group=context.group,
    )
    return body, keyboard, chosen, ui_state
