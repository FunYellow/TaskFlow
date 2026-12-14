import aiosqlite


class Repository:
    """Отдельное соединение и транзакция на операцию."""

    def __init__(self, path):
        self.path = path

    async def init(self):
        """Создать схему и начальный набор только для новой базы."""
        async with aiosqlite.connect(self.path) as db:
            await db.executescript("""
                PRAGMA foreign_keys=ON;
                CREATE TABLE IF NOT EXISTS categories(
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
                CREATE TABLE IF NOT EXISTS tasks(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 100),
                    category_id INTEGER NOT NULL REFERENCES categories(id),
                    priority TEXT NOT NULL CHECK(priority IN ('Низкий','Средний','Высокий')),
                    status TEXT NOT NULL CHECK(status IN ('План','В работе','Готово')),
                    due TEXT);
            """)
            if not await db.execute_fetchall("SELECT id FROM categories LIMIT 1"):
                await db.executescript("""
                    BEGIN;
                    INSERT INTO categories VALUES (1,'Учёба'),(2,'Работа'),(3,'Личное');
                    INSERT INTO tasks(title,category_id,priority,status,due) VALUES
                    ('Записаться в бассейн',3,'Низкий','Готово',date('now')),
                    ('Обновить портфолио',2,'Средний','План',NULL),
                    ('Вернуть книги в библиотеку',1,'Низкий','План',date('now','+5 days')),
                    ('Согласовать макет сайта',2,'Высокий','В работе',date('now','+2 days')),
                    ('Подготовить отчёт по практике',1,'Высокий','В работе',date('now','+1 day'));
                    COMMIT;
                """)

    async def query(self, sql, args=(), action="read"):
        """Материализовать строки до закрытия соединения."""
        async with aiosqlite.connect(self.path) as db:
            await db.execute("PRAGMA foreign_keys=ON")
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(sql, args)
            if action == "read":
                return [dict(row) for row in await cursor.fetchall()]
            await db.commit()
            return cursor.lastrowid if action == "create" else cursor.rowcount

    async def categories(self):
        return await self.query("SELECT * FROM categories ORDER BY id")

    async def tasks(self, q="", category_id=None, status=None, priority=None):
        """SQL отбирает точные совпадения, casefold учитывает кириллицу."""
        rows = await self.query("""
            SELECT * FROM tasks WHERE (:c IS NULL OR category_id=:c)
            AND (:s IS NULL OR status=:s) AND (:p IS NULL OR priority=:p)
            ORDER BY id DESC""", dict(c=category_id, s=status, p=priority))
        term = q.strip().casefold()
        return [row for row in rows if term in row["title"].casefold()]

    async def get(self, key):
        rows = await self.query("SELECT * FROM tasks WHERE id=?", (key,))
        return rows[0] if rows else None

    async def save(self, task, key=None):
        """Вернуть идентификатор записи либо None при отсутствии цели."""
        values = task.model_dump(mode="json")
        if key is None:
            return await self.query("""
                INSERT INTO tasks(title,category_id,priority,status,due)
                VALUES(:title,:category_id,:priority,:status,:due)""", values, "create")
        count = await self.query("""
            UPDATE tasks SET title=:title,category_id=:category_id,
            priority=:priority,status=:status,due=:due WHERE id=:id""",
            dict(values, id=key), "write")
        return key if count else None

    async def change(self, key, status):
        return await self.query("UPDATE tasks SET status=? WHERE id=?", (status, key), "write")

    async def delete(self, key):
        return await self.query("DELETE FROM tasks WHERE id=?", (key,), "write")
