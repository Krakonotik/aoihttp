import json

import aiosqlite
from aiohttp import web
from pydantic import ValidationError

from models import (
    AdCreate,
    AdUpdate,
    AdPartialUpdate,
    AdResponse,
    init_db,
)

DB_PATH = "ads.db"
routes = web.RouteTableDef()


def validate_json(data: dict, schema):
    return schema(**data)


async def get_ad_or_404(db: aiosqlite.Connection, ad_id: int) -> dict:
    async with db.execute(
        "SELECT id, title, description, owner, created_at FROM ads WHERE id = ?",
        (ad_id,),
    ) as cursor:
        row = await cursor.fetchone()
    if row is None:
        raise web.HTTPNotFound(text=f"Объявление с id={ad_id} не найдено")
    return {
        "id": row[0],
        "title": row[1],
        "description": row[2],
        "owner": row[3],
        "created_at": row[4],
    }


@web.middleware
async def error_middleware(request: web.Request, handler):
    try:
        return await handler(request)
    except web.HTTPException as ex:
        return web.json_response(
            {"error": ex.text or ex.reason},
            status=ex.status,
        )
    except ValidationError as ex:
        return web.json_response(
            {"error": "Ошибка валидации", "details": ex.errors()},
            status=422,
        )
    except json.JSONDecodeError:
        return web.json_response({"error": "Некорректный JSON"}, status=400)
    except Exception as ex:
        return web.json_response(
            {"error": f"Внутренняя ошибка сервера: {str(ex)}"},
            status=500,
        )


@routes.post("/ads")
async def create_ad(request: web.Request) -> web.Response:
    data = await request.json()
    ad_data = validate_json(data, AdCreate)
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO ads (title, description, owner) VALUES (?, ?, ?)",
            (ad_data.title, ad_data.description, ad_data.owner),
        )
        await db.commit()
        new_id = cursor.lastrowid
        await cursor.close()
        ad = await get_ad_or_404(db, new_id)
    return web.json_response(
        AdResponse(**ad).model_dump(mode="json"), status=201
    )


@routes.get("/ads/{ad_id:\\d+}")
async def get_ad(request: web.Request) -> web.Response:
    ad_id = int(request.match_info["ad_id"])
    async with aiosqlite.connect(DB_PATH) as db:
        ad = await get_ad_or_404(db, ad_id)
    return web.json_response(AdResponse(**ad).model_dump(mode="json"))


@routes.put("/ads/{ad_id:\\d+}")
async def update_ad(request: web.Request) -> web.Response:
    ad_id = int(request.match_info["ad_id"])
    data = await request.json()
    ad_data = validate_json(data, AdUpdate)
    async with aiosqlite.connect(DB_PATH) as db:
        await get_ad_or_404(db, ad_id)
        await db.execute(
            "UPDATE ads SET title = ?, description = ?, owner = ? WHERE id = ?",
            (ad_data.title, ad_data.description, ad_data.owner, ad_id),
        )
        await db.commit()
        ad = await get_ad_or_404(db, ad_id)
    return web.json_response(AdResponse(**ad).model_dump(mode="json"))


@routes.patch("/ads/{ad_id:\\d+}")
async def partial_update_ad(request: web.Request) -> web.Response:
    ad_id = int(request.match_info["ad_id"])
    data = await request.json()
    partial_data = validate_json(data, AdPartialUpdate)
    async with aiosqlite.connect(DB_PATH) as db:
        await get_ad_or_404(db, ad_id)
        update_fields = {
            field: getattr(partial_data, field)
            for field in ("title", "description", "owner")
            if getattr(partial_data, field) is not None
        }
        if not update_fields:
            raise web.HTTPBadRequest(
                text="Не передано ни одного поля для обновления"
            )
        set_clause = ", ".join(f"{field} = ?" for field in update_fields)
        values = list(update_fields.values()) + [ad_id]
        await db.execute(f"UPDATE ads SET {set_clause} WHERE id = ?", values)
        await db.commit()
        ad = await get_ad_or_404(db, ad_id)
    return web.json_response(AdResponse(**ad).model_dump(mode="json"))


@routes.delete("/ads/{ad_id:\\d+}")
async def delete_ad(request: web.Request) -> web.Response:
    ad_id = int(request.match_info["ad_id"])
    async with aiosqlite.connect(DB_PATH) as db:
        await get_ad_or_404(db, ad_id)
        await db.execute("DELETE FROM ads WHERE id = ?", (ad_id,))
        await db.commit()
    return web.Response(status=204)


async def create_app() -> web.Application:
    app = web.Application(middlewares=[error_middleware])
    app.add_routes(routes)
    await init_db(DB_PATH)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host="0.0.0.0", port=8080)
