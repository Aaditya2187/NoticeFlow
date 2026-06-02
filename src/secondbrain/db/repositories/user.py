from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.db.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        result = await self._session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id) -> User | None:
        result = await self._session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def upsert_from_telegram(
        self,
        telegram_id: int,
        display_name: str | None,
        timezone: str = "Asia/Kolkata",
    ) -> User:
        user = await self.get_by_telegram_id(telegram_id)
        if user is None:
            user = User(
                telegram_id=telegram_id,
                display_name=display_name,
                timezone=timezone,
            )
            self._session.add(user)
        else:
            if display_name:
                user.display_name = display_name
            user.timezone = timezone
        await self._session.flush()
        return user

    async def update_preferences(self, user: User, updates: dict) -> User:
        prefs = dict(user.preferences or {})
        prefs.update(updates)
        user.preferences = prefs
        await self._session.flush()
        return user

    async def get_by_extension_token(self, token: str) -> User | None:
        if not token:
            return None
        result = await self._session.execute(select(User))
        for user in result.scalars().all():
            stored = (user.preferences or {}).get("extension_token")
            if stored and stored == token:
                return user
        return None
