from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from secondbrain.bot.copy import FULL_HELP

router = Router(name="help")


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(FULL_HELP)
