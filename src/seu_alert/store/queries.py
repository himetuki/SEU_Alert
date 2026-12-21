"""SQLite 存取助手（P1）：事件 / item / 分发 / 过滤日志 / 去重映射恢复。

连接与 schema 初始化见 store/db.py；这里是管道用的读写函数。
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Optional

import aiosqlite

from ..contracts import ClassifiedEvent, RawEvent


async def insert_event(conn: aiosqlite.Connection, ev: RawEvent,
                       event_id: str, content_hash: str) -> None:
    await conn.execute(
        """INSERT OR IGNORE INTO events
           (event_id, source, group_id, group_name, sender_id, sender_card,
            msg_id, text, ts, at_all, content_hash, received_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (event_id, ev.source, ev.group_id, ev.group_name, ev.sender_id,
         ev.sender_card, ev.msg_id, ev.text, ev.ts, int(ev.at_all),
         content_hash, int(time.time())),
    )
    await conn.commit()


async def load_dedup_pairs(conn: aiosqlite.Connection) -> list[tuple[str, str]]:
    """hash → event_id 全量映射（启动时恢复去重状态）。"""
    rows = await (await conn.execute(
        "SELECT content_hash, event_id FROM events"
    )).fetchall()
    return [(r["content_hash"], r["event_id"]) for r in rows]


async def insert_item(conn: aiosqlite.Connection, item: ClassifiedEvent) -> None:
    """写入或整体更新一条 item。

    用 upsert 而不是 INSERT OR REPLACE：重复写入同一 event 时保留人工纠偏状态
    （review_lock / review_note，ADR-035）与首次入库时间，其余字段以本次为准。
    """
    await conn.execute(
        """INSERT INTO items
           (event_id, groups_json, cat, cat2, is_info, urg, action, has_ddl,
            course, scope, channel, stage, deadline, deadline_src, low_conf,
            verified, reminded_json, raw_text, model_calls_json, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(event_id) DO UPDATE SET
            groups_json=excluded.groups_json, cat=excluded.cat, cat2=excluded.cat2,
            is_info=excluded.is_info, urg=excluded.urg, action=excluded.action,
            has_ddl=excluded.has_ddl, course=excluded.course, scope=excluded.scope,
            channel=excluded.channel, stage=excluded.stage, deadline=excluded.deadline,
            deadline_src=excluded.deadline_src, low_conf=excluded.low_conf,
            verified=excluded.verified, reminded_json=excluded.reminded_json,
            raw_text=excluded.raw_text, model_calls_json=excluded.model_calls_json""",
        (item.event_id, json.dumps(item.groups, ensure_ascii=False), item.cat,
         item.cat2, item.is_info, item.urg, item.action, int(item.has_ddl),
         item.course, item.scope, item.channel, item.stage, item.deadline,
         item.deadline_src, int(item.low_conf), int(item.verified),
         item.reminded_json, item.raw_text,
         json.dumps(item.model_calls, ensure_ascii=False),
         item.created_at or int(time.time())),
    )
    await conn.commit()


async def get_item(conn: aiosqlite.Connection, event_id: str) -> Optional[aiosqlite.Row]:
    return await (await conn.execute(
        "SELECT * FROM items WHERE event_id=?", (event_id,)
    )).fetchone()


async def row_to_item(row: aiosqlite.Row) -> ClassifiedEvent:
    keys = row.keys()
    return ClassifiedEvent(
        event_id=row["event_id"],
        groups=json.loads(row["groups_json"]),
        cat=row["cat"], cat2=row["cat2"], is_info=row["is_info"], urg=row["urg"],
        action=row["action"], has_ddl=bool(row["has_ddl"]), course=row["course"],
        scope=row["scope"], channel=row["channel"], stage=row["stage"],
        deadline=row["deadline"], deadline_src=row["deadline_src"],
        low_conf=bool(row["low_conf"]),
        verified=(row["verified"] if "verified" in keys else 0),
        reminded_json=(row["reminded_json"] if "reminded_json" in keys else "[]"),
        raw_text=row["raw_text"],
        model_calls=json.loads(row["model_calls_json"] or "[]"),
        created_at=row["created_at"],
    )


async def add_item_group(conn: aiosqlite.Connection, event_id: str,
                         group_id: str) -> list[str]:
    """fan-in：把新来源群追加进 item.groups，返回更新后的群列表。"""
    row = await get_item(conn, event_id)
    if row is None:
        return []
    groups: list[str] = json.loads(row["groups_json"])
    if group_id not in groups:
        groups.append(group_id)
        await conn.execute(
            "UPDATE items SET groups_json=? WHERE event_id=?",
            (json.dumps(groups, ensure_ascii=False), event_id),
        )
        await conn.commit()
    return groups


async def insert_delivery(conn: aiosqlite.Connection, user_qq: str,
                          event_id: str, mode: str, path: str, kind: str,
                          urg: int) -> None:
    await conn.execute(
        """INSERT INTO deliveries
           (delivery_id, user_qq, event_id, mode, path, kind, urg, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (f"{user_qq}:{event_id}:{kind}", user_qq, event_id, mode, path,
         kind, urg, int(time.time())),
    )
    await conn.commit()


async def delivered_event_users(conn: aiosqlite.Connection,
                                event_id: str) -> set[str]:
    """该事件已分发过的用户（fan-in 时分发只补新命中的用户）。"""
    rows = await (await conn.execute(
        "SELECT DISTINCT user_qq FROM deliveries WHERE event_id=?", (event_id,)
    )).fetchall()
    return {r["user_qq"] for r in rows}


async def log_filtered(conn: aiosqlite.Connection, event_id: str | None,
                       stage: str, reason: str, detail: str = "") -> None:
    await conn.execute(
        """INSERT INTO filtered_log (event_id, stage, reason, detail, created_at)
           VALUES (?,?,?,?,?)""",
        (event_id, stage, reason, detail, int(time.time())),
    )
    await conn.commit()


async def insert_label(conn: aiosqlite.Connection, event_id: str | None,
                       source: str, cat: str | None = None,
                       note: str = "") -> None:
    await conn.execute(
        """INSERT INTO labels (event_id, source, cat, note, created_at)
           VALUES (?,?,?,?,?)""",
        (event_id, source, cat, note, int(time.time())),
    )
    await conn.commit()


async def recent_filtered_counts(conn: aiosqlite.Connection,
                                 since_ts: int) -> dict[str, int]:
    rows = await (await conn.execute(
        "SELECT stage, COUNT(*) AS n FROM filtered_log WHERE created_at>=? GROUP BY stage",
        (since_ts,),
    )).fetchall()
    return {r["stage"]: r["n"] for r in rows}


async def load_web_seen(conn: aiosqlite.Connection, source_id: str) -> set[str]:
    rows = await (await conn.execute(
        "SELECT notice_key FROM web_seen WHERE source_id=?", (source_id,)
    )).fetchall()
    return {r["notice_key"] for r in rows}


async def mark_web_seen(conn: aiosqlite.Connection, source_id: str,
                        notice_key: str) -> None:
    await conn.execute(
        "INSERT OR IGNORE INTO web_seen (source_id, notice_key, first_seen) VALUES (?,?,?)",
        (source_id, notice_key, int(time.time())),
    )
    await conn.commit()


# ---------------- 投稿 / 提醒 / 核验（ADR-023）----------------


async def insert_submission(conn: aiosqlite.Connection, *, submission_id: str,
                            user: str, course: str | None, group_id: str,
                            raw_text: str, image_path: str | None,
                            extracted_text: str, chain_used: str,
                            low_conf: bool, raw_event_id: str) -> None:
    await conn.execute(
        """INSERT INTO submissions
           (submission_id, user, course, group_id, raw_text, image_path,
            extracted_text, chain_used, low_conf, raw_event_id, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (submission_id, user, course, group_id, raw_text, image_path,
         extracted_text, chain_used, int(low_conf), raw_event_id,
         int(time.time())),
    )
    await conn.commit()


async def insert_reminder(conn: aiosqlite.Connection, event_id: str,
                          user_qq: str, fire_at: int, kind: str) -> bool:
    """插入提醒行；已存在返回 False（去重）。"""
    cur = await conn.execute(
        "INSERT OR IGNORE INTO reminders (event_id, user_qq, fire_at, kind) VALUES (?,?,?,?)",
        (event_id, user_qq, fire_at, kind),
    )
    await conn.commit()
    return cur.rowcount > 0


async def due_reminders(conn: aiosqlite.Connection, now_ts: int,
                        limit: int = 100) -> list:
    return await (await conn.execute(
        """SELECT * FROM reminders
           WHERE sent_at IS NULL AND fire_at<=? ORDER BY fire_at LIMIT ?""",
        (now_ts, limit),
    )).fetchall()


async def mark_reminder_sent(conn: aiosqlite.Connection, reminder_id: int,
                             path: str) -> None:
    await conn.execute(
        "UPDATE reminders SET sent_at=?, path=? WHERE reminder_id=?",
        (int(time.time()), path, reminder_id),
    )
    await conn.commit()


async def add_vote(conn: aiosqlite.Connection, event_id: str, user_qq: str,
                   kind: str, note: str = "") -> bool:
    if kind not in ("confirm", "report"):
        raise ValueError(f"vote.kind 非法: {kind!r}")
    cur = await conn.execute(
        "INSERT OR IGNORE INTO votes (event_id, user_qq, kind, note, created_at) VALUES (?,?,?,?,?)",
        (event_id, user_qq, kind, note, int(time.time())),
    )
    await conn.commit()
    return cur.rowcount > 0


async def vote_counts(conn: aiosqlite.Connection, event_id: str) -> dict[str, int]:
    rows = await (await conn.execute(
        "SELECT kind, COUNT(*) AS n FROM votes WHERE event_id=? GROUP BY kind",
        (event_id,),
    )).fetchall()
    return {r["kind"]: r["n"] for r in rows}


async def upsert_user(conn: aiosqlite.Connection, user_qq: str,
                      pushplus_token: str | None = None) -> None:
    await conn.execute(
        "INSERT OR IGNORE INTO users (user_qq, joined_at) VALUES (?,?)",
        (user_qq, int(time.time())),
    )
    if pushplus_token is not None:
        await conn.execute(
            "UPDATE users SET pushplus_token=? WHERE user_qq=?",
            (pushplus_token, user_qq),
        )
    await conn.commit()


async def user_pushplus_token(conn: aiosqlite.Connection, user_qq: str) -> str:
    row = await (await conn.execute(
        "SELECT pushplus_token FROM users WHERE user_qq=?", (user_qq,)
    )).fetchone()
    return (row["pushplus_token"] or "") if row else ""


async def set_item_verified(conn: aiosqlite.Connection, event_id: str,
                            verified: int) -> None:
    await conn.execute("UPDATE items SET verified=? WHERE event_id=?",
                       (int(verified), event_id))
    await conn.commit()


async def latest_delivery_event(conn: aiosqlite.Connection,
                                user_qq: str) -> Optional[str]:
    """该用户最近一次分发对应的事件 id（/confirm 不带参数时用）。"""
    row = await (await conn.execute(
        "SELECT event_id FROM deliveries WHERE user_qq=? ORDER BY created_at DESC LIMIT 1",
        (user_qq,),
    )).fetchone()
    return row["event_id"] if row else None


# ---------------- 审核追踪 / 纠偏 / 重审（ADR-035）----------------

_RESP_MAX = 4000


async def insert_model_call(conn: aiosqlite.Connection, *, endpoint: str,
                            model: str = "", layer: str = "", stage: str = "",
                            state_hash: Optional[str] = None,
                            questions: Optional[int] = None,
                            resp_json: Optional[str] = None,
                            latency_ms: int = 0, trace_id: str = "",
                            in_tokens: int = 0, out_tokens: int = 0,
                            ok: bool = True, err: Optional[str] = None,
                            ref: Optional[str] = None,
                            verdict_json: Optional[str] = None) -> None:
    await conn.execute(
        """INSERT INTO model_calls
           (endpoint, model, state_hash, questions, resp_json, latency_ms, trace_id,
            in_tokens, out_tokens, ok, err, created_at, layer, stage, ref, verdict_json)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (endpoint, model, state_hash, questions,
         (resp_json or "")[:_RESP_MAX] or None, int(latency_ms), trace_id or "",
         int(in_tokens or 0), int(out_tokens or 0), int(bool(ok)),
         (err or "")[:300] or None, int(time.time()), layer, stage, ref,
         verdict_json),
    )
    await conn.commit()


def make_call_sink(conn: aiosqlite.Connection):
    """把审核追踪的调用记录落到 model_calls 表；写库失败只打印，不影响主流程。"""
    async def _sink(rec) -> None:
        try:
            await insert_model_call(
                conn, endpoint=getattr(rec, "endpoint", ""), model=rec.model,
                layer=rec.layer, stage=rec.stage, state_hash=rec.state_hash,
                questions=rec.questions or None,
                resp_json=json.dumps(rec.resp, ensure_ascii=False)[:_RESP_MAX]
                if rec.resp else None,
                latency_ms=rec.latency_ms, trace_id=rec.trace_id,
                in_tokens=rec.in_tokens, out_tokens=rec.out_tokens, ok=rec.ok,
                err=rec.err or None, ref=rec.ref or None,
                verdict_json=json.dumps(rec.verdict, ensure_ascii=False)
                if rec.verdict else None)
        except Exception as e:                  # 落库是旁路：绝不让它打断审核
            print(f"[telemetry] model_calls 写入失败: {e!r}")
    return _sink


async def recent_model_calls(conn: aiosqlite.Connection, limit: int = 40,
                             layer: Optional[str] = None) -> list[dict]:
    sql = ("SELECT call_id, endpoint, model, layer, stage, ref, latency_ms, trace_id, "
           "in_tokens, out_tokens, ok, err, created_at, questions, verdict_json "
           "FROM model_calls")
    args: tuple = ()
    if layer and layer != "all":
        sql += " WHERE layer=?"
        args = (layer,)
    sql += " ORDER BY call_id DESC LIMIT ?"
    rows = await (await conn.execute(sql, args + (int(limit),))).fetchall()
    out = []
    for r in rows:
        try:
            verdict = json.loads(r["verdict_json"]) if r["verdict_json"] else None
        except ValueError:
            verdict = None
        out.append({
            "id": r["call_id"], "layer": r["layer"], "stage": r["stage"],
            "model": r["model"], "ok": bool(r["ok"]),
            "latency_ms": r["latency_ms"], "in_tokens": r["in_tokens"] or 0,
            "out_tokens": r["out_tokens"] or 0, "err": r["err"] or "",
            "ref": r["ref"] or "", "created_at": r["created_at"],
            "trace_id": r["trace_id"] or "", "verdict": verdict,
            "title": (verdict or {}).get("title", ""),
        })
    return out


async def model_call_counts(conn: aiosqlite.Connection,
                            since_ts: int) -> dict[str, dict[str, int]]:
    rows = await (await conn.execute(
        """SELECT layer, COUNT(*) AS n, SUM(ok) AS ok FROM model_calls
           WHERE created_at>=? GROUP BY layer""", (since_ts,))).fetchall()
    return {r["layer"]: {"n": r["n"], "ok": r["ok"] or 0} for r in rows}


async def insert_review_label(conn: aiosqlite.Connection, event_id: Optional[str],
                              source: str, *, cat: Optional[str] = None,
                              cat2: Optional[str] = None, urg: Optional[int] = None,
                              note: str = "",
                              prev_cat: Optional[str] = None) -> None:
    """带完整字段的标注（复核确认 / 纠偏 / 影子判定），是纠偏样本的来源。"""
    await conn.execute(
        """INSERT INTO labels (event_id, source, cat, cat2, urg, note, prev_cat, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (event_id, source, cat, cat2, urg, note, prev_cat, int(time.time())),
    )
    await conn.commit()


async def set_item_review(conn: aiosqlite.Connection, event_id: str, *,
                          lock: bool = True, note: Optional[str] = None,
                          cat: Optional[str] = None, cat2: Optional[str] = None,
                          urg: Optional[int] = None) -> bool:
    """标记 / 改写一条判定（管理员纠偏）；条目不存在返回 False。"""
    sets = ["review_lock=?"]
    args: list = [int(lock)]
    if note is not None:
        sets.append("review_note=?")
        args.append(note)
    if cat is not None:
        sets += ["cat=?", "cat2=?", "urg=?"]
        args += [cat, cat2 or cat, int(urg if urg is not None else 1)]
    args.append(event_id)
    cur = await conn.execute(
        f"UPDATE items SET {', '.join(sets)} WHERE event_id=?", args)
    await conn.commit()
    return (cur.rowcount or 0) > 0


async def review_samples(conn: aiosqlite.Connection, limit: int) -> list[dict]:
    """管理员纠偏样本：最近 N 条 review 标注 + 对应原文首行。"""
    rows = await (await conn.execute(
        """SELECT l.cat, l.prev_cat, i.raw_text FROM labels l
           LEFT JOIN items i ON i.event_id = l.event_id
           WHERE l.source='review' AND l.cat IS NOT NULL
           ORDER BY l.label_id DESC LIMIT ?""", (int(limit),))).fetchall()
    out = []
    for r in rows:
        title = (r["raw_text"] or "").split("\n", 1)[0].strip()[:80]
        if not title:
            continue
        prev = r["prev_cat"] or ""
        out.append({"text": title, "cat": r["cat"],
                    "wrong": prev if prev and prev != r["cat"] else None})
    return out


_ITEM_FILTERS = {
    "all": "",
    "low_conf": " AND i.low_conf=1",
    "locked": " AND i.review_lock=1",
    "corrected": " AND EXISTS(SELECT 1 FROM labels c WHERE c.event_id=i.event_id "
                 "AND c.source='review')",
}


async def review_item_rows(conn: aiosqlite.Connection, limit: int = 40,
                           flt: str = "all", q: str = "") -> tuple[list[dict], int]:
    """最近判定样本（含影子判定与纠偏状态），返回 (行, 满足条件的总数)。"""
    where = "WHERE 1=1" + _ITEM_FILTERS.get(flt, "")
    args: list = []
    if q:
        like = f"%{q}%"
        where += " AND (i.raw_text LIKE ? OR i.cat LIKE ? OR i.groups_json LIKE ?)"
        args += [like, like, like]
    total = (await (await conn.execute(
        f"SELECT COUNT(*) AS n FROM items i {where}", args)).fetchone())["n"]
    rows = await (await conn.execute(
        f"""SELECT i.event_id, i.cat, i.cat2, i.urg, i.is_info, i.low_conf,
                   i.review_lock, i.review_note, i.model_calls_json, i.groups_json,
                   i.raw_text, i.created_at, i.deadline,
                   (SELECT s.cat FROM labels s WHERE s.event_id=i.event_id
                     AND s.source='shadow' ORDER BY s.label_id DESC LIMIT 1) AS shadow_cat,
                   EXISTS(SELECT 1 FROM labels c WHERE c.event_id=i.event_id
                     AND c.source='review') AS corrected
            FROM items i {where}
            ORDER BY i.created_at DESC LIMIT ?""", args + [int(limit)])).fetchall()
    out = []
    for r in rows:
        out.append({
            "event_id": r["event_id"], "cat": r["cat"], "cat2": r["cat2"],
            "urg": r["urg"], "is_info": r["is_info"],
            "low_conf": bool(r["low_conf"]), "review_lock": bool(r["review_lock"]),
            "review_note": r["review_note"] or "",
            "corrected": bool(r["corrected"]),
            "shadow_cat": r["shadow_cat"],
            "model_calls": json.loads(r["model_calls_json"] or "[]"),
            "groups": json.loads(r["groups_json"] or "[]"),
            "title": (r["raw_text"] or "").split("\n", 1)[0].strip()[:80],
            "text": (r["raw_text"] or "")[:200],
            "created_at": r["created_at"], "deadline": r["deadline"],
        })
    return out, total


async def review_stats(conn: aiosqlite.Connection, since_ts: int) -> dict:
    async def _one(sql: str, args: tuple = ()) -> dict:
        return dict(await (await conn.execute(sql, args)).fetchone())

    async def _group(sql: str, args: tuple = ()) -> list:
        return [dict(r) for r in await (await conn.execute(sql, args)).fetchall()]

    totals = await _one("SELECT COUNT(*) AS items_total, SUM(low_conf) AS low_conf, "
                        "SUM(low_conf AND review_lock=0) AS low_conf_unlocked, "
                        "SUM(low_conf AND review_lock=1) AS low_conf_locked, "
                        "SUM(review_lock) AS locked FROM items")
    dropped = await _one("SELECT SUM(stage='jev_drop') AS n FROM filtered_log")
    cats = await _group("SELECT cat, COUNT(*) AS n FROM items GROUP BY cat ORDER BY n DESC")
    calls = await _group("SELECT layer, COUNT(*) AS n, SUM(ok) AS ok FROM model_calls "
                         "WHERE created_at>=? GROUP BY layer", (since_ts,))
    week = await _group(
        "SELECT stage, COUNT(*) AS n FROM filtered_log WHERE created_at>=? GROUP BY stage",
        (since_ts,))
    reviewed = await _one("SELECT COUNT(*) AS n FROM labels WHERE source='review'")
    return {
        "items_total": totals["items_total"] or 0,
        "low_conf": totals["low_conf"] or 0,
        "low_conf_unlocked": totals["low_conf_unlocked"] or 0,
        "low_conf_locked": totals["low_conf_locked"] or 0,
        "locked": totals["locked"] or 0,
        "corrected": reviewed["n"] or 0,
        "dropped_jev": dropped["n"] or 0,
        "by_cat": cats,
        "filtered_7d": {r["stage"]: r["n"] for r in week},
        "calls_24h": {r["layer"]: {"n": r["n"], "ok": r["ok"] or 0} for r in calls},
    }


async def review_feedback_counts(conn: aiosqlite.Connection) -> dict[str, int]:
    """判对（确认无误）与纠偏（模型判错）各多少次——提示词偏好学习的样本来源。"""
    row = dict(await (await conn.execute(
        """SELECT SUM(prev_cat IS NULL) AS confirmed,
                  SUM(prev_cat IS NOT NULL AND prev_cat != cat) AS corrected
           FROM labels WHERE source='review'""")).fetchone())
    return {"positive": row["confirmed"] or 0, "negative": row["corrected"] or 0}


_RERUN_COLS = ("i.event_id, i.cat, i.cat2, i.urg, i.is_info, i.low_conf, i.action, "
               "i.has_ddl, i.raw_text, i.groups_json, i.created_at, i.model_calls_json, "
               "i.course, i.scope, i.channel, i.stage, i.deadline, i.deadline_src, "
               "i.verified, i.reminded_json, "
               "e.source, e.group_id, e.group_name, e.sender_id, e.sender_card, "
               "e.ts, e.at_all")


def _rerun_row(r) -> dict:
    groups = json.loads(r["groups_json"] or "[]")
    gid = r["group_id"] or (groups[0] if groups else "")
    return {
        "event_id": r["event_id"], "cat": r["cat"], "cat2": r["cat2"],
        "urg": r["urg"], "is_info": r["is_info"], "low_conf": bool(r["low_conf"]),
        "action": r["action"], "has_ddl": bool(r["has_ddl"]),
        "raw_text": r["raw_text"], "groups": groups, "created_at": r["created_at"],
        "model_calls": json.loads(r["model_calls_json"] or "[]"),
        "course": r["course"], "scope": r["scope"], "channel": r["channel"],
        "stage": r["stage"], "deadline": r["deadline"], "deadline_src": r["deadline_src"],
        "verified": r["verified"], "reminded_json": r["reminded_json"],
        "source": r["source"] or ("web_crawl" if gid.startswith("web-") else "qq_group"),
        "group_id": gid, "group_name": r["group_name"] or "",
        "sender_id": r["sender_id"] or "", "sender_card": r["sender_card"] or "",
        "ts": r["ts"] or 0, "at_all": bool(r["at_all"]),
    }


async def items_for_rerun(conn: aiosqlite.Connection, mode: str,
                          limit: int) -> list[dict]:
    """重审候选：已入库且未被管理员锁定；mode=low_conf 只取低置信条目。"""
    extra = " AND i.low_conf=1" if mode == "low_conf" else ""
    rows = await (await conn.execute(
        f"""SELECT {_RERUN_COLS} FROM items i LEFT JOIN events e ON e.event_id=i.event_id
            WHERE i.review_lock=0{extra}
            ORDER BY i.created_at DESC LIMIT ?""", (int(limit),))).fetchall()
    return [_rerun_row(r) for r in rows]


async def dropped_events_for_rerun(conn: aiosqlite.Connection,
                                   limit: int) -> list[dict]:
    """被模型丢弃、尚未恢复入库的事件（复核误杀用）。"""
    rows = await (await conn.execute(
        """SELECT f.filter_id, f.reason AS drop_reason, e.event_id, e.source, e.group_id,
                  e.group_name, e.sender_id, e.sender_card, e.msg_id, e.text AS raw_text,
                  e.ts, e.at_all
           FROM filtered_log f JOIN events e ON e.event_id=f.event_id
           WHERE f.stage='jev_drop'
             AND NOT EXISTS(SELECT 1 FROM items i WHERE i.event_id=f.event_id)
           ORDER BY f.created_at DESC LIMIT ?""", (int(limit),))).fetchall()
    out = []
    for r in rows:
        out.append({
            "filter_id": r["filter_id"], "drop_reason": r["drop_reason"] or "",
            "event_id": r["event_id"], "source": r["source"],
            "group_id": r["group_id"], "group_name": r["group_name"] or "",
            "sender_id": r["sender_id"] or "", "sender_card": r["sender_card"] or "",
            "raw_text": r["raw_text"], "groups": [r["group_id"]],
            "ts": r["ts"] or 0, "at_all": bool(r["at_all"]),
        })
    return out


async def apply_review(conn: aiosqlite.Connection, event_id: str, *, cat: str,
                       cat2: str, urg: int, is_info: float, low_conf: bool,
                       action: str, model_calls: list[str]) -> bool:
    """重审写回；已锁定的条目不会被覆盖（WHERE review_lock=0）。"""
    cur = await conn.execute(
        """UPDATE items SET cat=?, cat2=?, urg=?, is_info=?, low_conf=?, action=?,
                            model_calls_json=?
           WHERE event_id=? AND review_lock=0""",
        (cat, cat2, int(urg), float(is_info), int(bool(low_conf)), action,
         json.dumps(model_calls, ensure_ascii=False), event_id))
    await conn.commit()
    return (cur.rowcount or 0) > 0


async def get_event(conn: aiosqlite.Connection, event_id: str) -> Optional[aiosqlite.Row]:
    return await (await conn.execute(
        "SELECT * FROM events WHERE event_id=?", (event_id,))).fetchone()
