import logging
import uuid
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import MSG_DISCARDED, MSG_SAVED_NONE, saved_message
from secondbrain.bot.date_edit import (
    apply_manual_date,
    looks_like_date_correction,
    parse_date_edit_message,
    parse_manual_date,
    resolve_edit_item_index,
    ui_confirmation_message_id,
    ui_pending_date_edit,
    ui_set_confirmation_message_id,
    ui_set_pending_date_edit,
)
from secondbrain.bot.personalized import render_confirmation
from secondbrain.bot.ui_selection import select_all, select_none, selected_for_save, toggle_selection
from secondbrain.config import get_settings
from secondbrain.db.repositories.ingestion import IngestionRepository
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.personalization import build_context, choose_indices
from secondbrain.domain.task_service import TaskService
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1

router = Router(name="confirm")
logger = logging.getLogger(__name__)


def _date_options_for_item(item: ExtractionItemV1) -> list[str]:
    resolution = item.ends_at_resolution
    if not resolution:
        return [item.ends_at] if item.ends_at else []
    values = [resolution.recommended]
    for alt in resolution.alternatives:
        values.append(alt.value)
    seen: set[str] = set()
    unique: list[str] = []
    for v in values:
        if v and v not in seen:
            seen.add(v)
            unique.append(v)
    return unique


def _ui_state(payload: dict) -> dict:
    return dict(payload.get("_ui", {}))


def _write_ui_state(payload: dict, ui: dict) -> None:
    payload["_ui"] = ui


def _visible_indices(result: ExtractionResultV1, user, ui: dict) -> list[int]:
    context = build_context(user, override_group=ui.get("group"), ui=ui)
    return choose_indices(result, context).indices


async def _render_and_store(
    session: AsyncSession,
    ingestion_id: uuid.UUID,
    user,
    ui: dict,
) -> tuple[str, object]:
    ingestion_repo = IngestionRepository(session)
    ingestion = await ingestion_repo.get_by_id(ingestion_id)
    extraction = await ingestion_repo.get_extraction(ingestion_id)
    if extraction is None:
        raise ValueError("No extraction data")

    payload = dict(extraction.structured or {})
    result = ExtractionResultV1.model_validate(payload)
    overall = extraction.overall_confidence or 0.0
    email_subject = None
    ingestion_channel = ingestion.source_type if ingestion else None
    if ingestion and ingestion.source_type == "gmail":
        from secondbrain.integrations.gmail import subject_from_ingestion_text

        email_subject = subject_from_ingestion_text(ingestion.raw_text)
    body, keyboard, _, ui = render_confirmation(
        ingestion_id=ingestion_id,
        user=user,
        result=result,
        overall_confidence=overall,
        ui_state=ui,
        ingestion_channel=ingestion_channel,
        email_subject=email_subject,
    )
    _write_ui_state(payload, ui)
    extraction.structured = payload
    await session.flush()
    return body, keyboard


@router.callback_query(F.data.startswith("cfm:"))
async def handle_confirm_callback(callback: CallbackQuery, session: AsyncSession) -> None:
    if not callback.data or not callback.from_user:
        return

    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer("Invalid action")
        return

    action = parts[1]
    short_id = parts[2]

    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if user is None:
        await callback.answer("Send /start first")
        return

    ingestion_repo = IngestionRepository(session)

    interactive = action in ("view", "grp", "sel", "all", "none", "edt")
    if action in ("save", "discard", "dt", "edt") or interactive:
        ingestion = await ingestion_repo.get_by_short_id(short_id, user.id)
        if ingestion is None:
            await callback.answer("This confirmation expired. Send the notice again.")
            return
        ingestion_id = ingestion.id
    else:
        await callback.answer("Unknown action")
        return

    if interactive:
        extraction = await ingestion_repo.get_extraction(ingestion_id)
        if extraction is None:
            await callback.answer("No extraction data")
            return
        payload = dict(extraction.structured or {})
        ui = _ui_state(payload)
        result = ExtractionResultV1.model_validate(payload)
        visible = _visible_indices(result, user, ui)

        if action == "view" and len(parts) >= 4:
            ui["show_all"] = parts[3] == "all"
            if parts[3] not in ("all", "me"):
                await callback.answer("Unknown view mode")
                return
        elif action == "grp" and len(parts) >= 4:
            ui["group"] = parts[3].strip()
            ui["show_all"] = False
            visible = _visible_indices(result, user, ui)
        elif action == "sel" and len(parts) >= 4:
            ui = toggle_selection(ui, int(parts[3]), visible)
        elif action == "all":
            ui = select_all(ui, visible)
        elif action == "none":
            ui = select_none(ui)
        elif action == "edt" and len(parts) >= 4:
            item_idx = int(parts[3])
            if item_idx not in visible:
                await callback.answer("That event is not on this card.", show_alert=True)
                return
            ui = ui_set_pending_date_edit(ui, item_idx)
            if callback.message:
                ui = ui_set_confirmation_message_id(ui, callback.message.message_id)

        body, keyboard = await _render_and_store(session, ingestion_id, user, ui)
        if action == "edt":
            item = result.items[int(parts[3])]
            body += (
                f"\n\n<i>Send the correct date for <b>{item.title}</b>, "
                "e.g. </i><code>15 June 2026</code><i> or </i><code>12th june 5pm</code>"
            )
            await callback.answer("Waiting for your date message")
        else:
            await callback.answer("Updated")
        if callback.message:
            await callback.message.edit_text(body, reply_markup=keyboard)
        return

    if action == "discard":
        await ingestion_repo.mark_discarded(ingestion)
        await callback.answer("Discarded")
        if callback.message:
            await callback.message.edit_text(MSG_DISCARDED)
        return

    if action == "dt" and len(parts) >= 5:
        item_idx = int(parts[3])
        opt_idx = int(parts[4])
        await _apply_date_choice(session, callback, ingestion_id, item_idx, opt_idx, user)
        return

    if action == "save":
        task_service = TaskService(session)
        try:
            extraction = await ingestion_repo.get_extraction(ingestion_id)
            selected_indices: set[int] | None = None
            if extraction:
                payload = dict(extraction.structured or {})
                ui = _ui_state(payload)
                result = ExtractionResultV1.model_validate(payload)
                visible = _visible_indices(result, user, ui)
                selected_indices = selected_for_save(ui, visible)
                if not selected_indices:
                    await callback.answer("Select at least one event to save.", show_alert=True)
                    return
            tasks = await task_service.commit_ingestion(
                user.id,
                ingestion_id,
                item_indices=selected_indices,
            )
        except ValueError as exc:
            await callback.answer(str(exc), show_alert=True)
            return
        except Exception:
            logger.exception("Commit failed")
            await callback.answer("Could not save. Try again.", show_alert=True)
            return

        count = len(tasks)
        settings = get_settings()
        cal_conf = (user.preferences or {}).get("google_calendar", {})
        calendar_on = (
            settings.enable_calendar_sync
            and cal_conf.get("enabled")
            and bool(cal_conf.get("refresh_token"))
        )
        await callback.answer("Saved!")
        if callback.message:
            if count == 0:
                text = MSG_SAVED_NONE
            else:
                text = saved_message(calendar_queued=calendar_on)
            await callback.message.edit_text(text)
        return


async def _apply_date_choice(
    session: AsyncSession,
    callback: CallbackQuery,
    ingestion_id: uuid.UUID,
    item_idx: int,
    opt_idx: int,
    user,
) -> None:
    ingestion_repo = IngestionRepository(session)
    extraction = await ingestion_repo.get_extraction(ingestion_id)
    if extraction is None:
        await callback.answer("No extraction data")
        return

    payload = dict(extraction.structured or {})
    ui = _ui_state(payload)
    result = ExtractionResultV1.model_validate(payload)
    if item_idx < 0 or item_idx >= len(result.items):
        await callback.answer("Invalid item")
        return

    item = result.items[item_idx]
    options = _date_options_for_item(item)
    if opt_idx < 0 or opt_idx >= len(options):
        await callback.answer("Invalid date option")
        return

    iso_value = options[opt_idx]
    item.ends_at = iso_value
    if item.ends_at_resolution:
        item.ends_at_resolution.recommended = iso_value
        item.ends_at_resolution.is_ambiguous = False

    payload = result.model_dump(mode="json") | {"_ui": ui}
    extraction.structured = payload

    body, keyboard = await _render_and_store(session, ingestion_id, user, ui)
    await callback.answer("Date updated")
    if callback.message:
        await callback.message.edit_text(body, reply_markup=keyboard)


def _message_received_at(message: Message) -> datetime | None:
    if not message.date:
        return None
    dt = message.date
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def _apply_date_correction_message(
    message: Message,
    session: AsyncSession,
    ingestion,
    user,
) -> bool:
    """Apply a date phrase to the open review card. Returns True if handled."""
    ingestion_repo = IngestionRepository(session)
    extraction = await ingestion_repo.get_extraction(ingestion.id)
    if extraction is None:
        await message.answer("This review card expired. Send the notice again.")
        return True

    payload = dict(extraction.structured or {})
    ui = _ui_state(payload)
    result = ExtractionResultV1.model_validate(payload)
    visible = _visible_indices(result, user, ui)

    item_num, _ = parse_date_edit_message(message.text or "", user.timezone)
    item_idx = resolve_edit_item_index(
        item_num,
        ui_pending_date_edit(ui),
        visible,
    )
    if item_idx is None:
        await message.answer(
            "Which event is this for? Tap 📅 Date on the review card first, "
            "or send <code>1: day after tomorrow</code> if there are multiple events."
        )
        return True

    received = _message_received_at(message)
    parsed = parse_manual_date(message.text or "", user.timezone, received_at=received)
    if parsed is None:
        await message.answer(
            "I couldn't read that date. Try again, e.g. "
            "<code>day after tomorrow</code>, <code>15 June 2026</code>, or <code>12th june 5pm</code>."
        )
        return True

    item = result.items[item_idx]
    apply_manual_date(item, parsed, user.timezone)
    ui = ui_set_pending_date_edit(ui, None)

    payload = result.model_dump(mode="json") | {"_ui": ui}
    extraction.structured = payload

    body, keyboard = await _render_and_store(session, ingestion.id, user, ui)
    confirm_id = ui_confirmation_message_id(ui) or ui.get("confirm_message_id")
    if confirm_id and message.bot:
        try:
            await message.bot.edit_message_text(
                body,
                chat_id=message.chat.id,
                message_id=confirm_id,
                reply_markup=keyboard,
            )
        except Exception:
            logger.debug("Could not edit review card message %s", confirm_id)
    await message.answer(
        f"Updated <b>{item.title}</b> to the date you sent. Check the review card, then Save selected."
    )
    return True


class PendingDateEditFilter(BaseFilter):
    async def __call__(self, message: Message, session: AsyncSession) -> bool:
        if not message.from_user or not message.text:
            return False
        if message.text.strip().startswith("/"):
            return False
        user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
        if user is None:
            return False
        ingestion = await IngestionRepository(session).get_awaiting_with_pending_date_edit(
            user.id
        )
        return ingestion is not None


class CasualDateCorrectionFilter(BaseFilter):
    """Follow-up like 'day after tomorrow actually' on a recent review card."""

    async def __call__(self, message: Message, session: AsyncSession) -> bool:
        if not message.from_user or not message.text:
            return False
        if message.text.strip().startswith("/"):
            return False
        if not looks_like_date_correction(message.text):
            return False
        user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
        if user is None:
            return False
        repo = IngestionRepository(session)
        if await repo.get_awaiting_with_pending_date_edit(user.id):
            return False
        ingestion = await repo.get_latest_awaiting_confirmation(user.id, within_minutes=25)
        return ingestion is not None


@router.message(CasualDateCorrectionFilter())
async def handle_casual_date_correction(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
    if user is None:
        return
    ingestion = await IngestionRepository(session).get_latest_awaiting_confirmation(
        user.id, within_minutes=25
    )
    if ingestion is None:
        return
    await _apply_date_correction_message(message, session, ingestion, user)


@router.message(PendingDateEditFilter())
async def handle_manual_date_edit(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
    if user is None:
        return
    ingestion = await IngestionRepository(session).get_awaiting_with_pending_date_edit(
        user.id
    )
    if ingestion is None:
        return
    await _apply_date_correction_message(message, session, ingestion, user)
