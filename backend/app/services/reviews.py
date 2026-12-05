"""리뷰(계약 10절, FR-060). 소유: backend-engineer (T021).

- 배달·포장이 끝난(delivered·picked_up) 실제 주문 1건에 리뷰 1개. 주문이 없는 가게에는 리뷰도 평점도 없다(rating: null).
- 데모 가게 주문의 리뷰는 is_demo=1 로 표시한다(가짜 리뷰를 실제처럼 보이지 않는다 — 헌장 2-3).
- 쓴 사람 이름은 가려서 보인다(첫 글자만). 다른 사람의 리뷰에는 주문 번호를 보이지 않는다.
"""
from __future__ import annotations

from ..core import audit, clock, errors, events
from ..domain.order_state import DONE_OK
from . import catalog

WRITE_ROLES = ("general", "guardian")
LIST_ROLES = ("general", "guardian", "merchant", "admin")
BODY_MAX = 500


def _mask(name: str | None) -> str:
    name = (name or "").strip()
    if not name:
        return "고객"
    return name[0] + "*" * max(1, len(name) - 1)


def to_api(r, viewer_user_id: int | None, order_public_id: str | None = None) -> dict:
    mine = viewer_user_id is not None and r["user_id"] == viewer_user_id
    return {"id": r["id"], "order_id": order_public_id if mine else None, "restaurant_id": r["restaurant_id"],
            "author_name": _mask(r["author_name"]), "rating": r["rating"], "body": r["body"], "is_demo": bool(r["is_demo"]),
            "merchant_reply": r["merchant_reply"], "merchant_replied_at": r["merchant_replied_at"], "created_at": r["created_at"],
            "mine": mine}


_SELECT = """SELECT rv.*, u.display_name AS author_name, o.public_id AS order_public_id
             FROM reviews rv JOIN users u ON u.id = rv.user_id LEFT JOIN orders o ON o.id = rv.order_id"""


def _get(conn, review_id: int):
    return conn.execute(_SELECT + " WHERE rv.id = ?", (review_id,)).fetchone()


def _clean_body(body):
    if body is None:
        return None
    if not isinstance(body, str):
        raise errors.bad_request("invalid_review", "리뷰 내용을 다시 확인해 주세요", fields={"body": "글자로 넣어 주세요"})
    body = body.strip()
    if len(body) > BODY_MAX:
        raise errors.bad_request("invalid_review", "리뷰 내용을 다시 확인해 주세요", fields={"body": f"{BODY_MAX}자 안으로 써 주세요"})
    return body or None


def _check_rating(rating):
    if not isinstance(rating, int) or isinstance(rating, bool) or not 1 <= rating <= 5:
        raise errors.bad_request("invalid_review", "별점을 다시 확인해 주세요", fields={"rating": "1~5 사이로 골라 주세요"})
    return rating


def list_for_restaurant(conn, actor, restaurant_id: int, *, limit: int | None = None, before: int | None = None) -> dict:
    if actor is not None and actor.role not in LIST_ROLES:
        raise errors.forbidden("forbidden_role", "이 화면에서는 리뷰를 볼 수 없어요")
    catalog.visible_restaurant(conn, restaurant_id, actor)
    limit = catalog.page(limit)
    sql, params = _SELECT + " WHERE rv.restaurant_id = ? AND rv.status = 'visible'", [restaurant_id]
    if before is not None:
        sql += " AND rv.id < ?"
        params.append(before)
    rows = conn.execute(sql + " ORDER BY rv.id DESC LIMIT ?", params + [limit + 1]).fetchall()
    viewer = actor.user_id if actor else None
    return {"reviews": [to_api(r, viewer, r["order_public_id"]) for r in rows[:limit]],
            "rating": catalog.ratings(conn, [restaurant_id]).get(restaurant_id), "has_more": len(rows) > limit}


def create(conn, actor, order_public_id: str, rating, body=None) -> dict:
    """쓰기 트랜잭션 안에서. 그 주문을 먹은 사람(일반) 또는 넣은 사람(보호자 대리)만."""
    if actor.role not in WRITE_ROLES:
        raise errors.forbidden("forbidden_role", "이 계정으로는 리뷰를 쓸 수 없어요")
    rating, body = _check_rating(rating), _clean_body(body)
    o = conn.execute("SELECT * FROM orders WHERE public_id = ?", (order_public_id,)).fetchone()
    if not o or actor.user_id not in (o["user_id"], o["placed_by_user_id"]):
        raise errors.not_found("주문을 찾을 수 없어요")
    if o["status"] not in DONE_OK:
        raise errors.conflict("order_not_completed", "배달이나 포장이 끝난 주문에만 리뷰를 쓸 수 있어요")
    ex = conn.execute("SELECT * FROM reviews WHERE order_id = ?", (o["id"],)).fetchone()
    if ex and ex["status"] != "deleted":
        raise errors.conflict("review_exists", "이 주문에는 이미 리뷰를 썼어요")
    r = conn.execute("SELECT status FROM restaurants WHERE id = ?", (o["restaurant_id"],)).fetchone()
    is_demo = 1 if r and r["status"] == "demo" else 0
    now = clock.now_iso()
    if ex:      # 지웠던 리뷰를 다시 쓰는 경우(주문 1건에 1줄 — 같은 줄을 되살린다)
        rid = ex["id"]
        conn.execute("""UPDATE reviews SET user_id = ?, rating = ?, body = ?, is_demo = ?, status = 'visible', merchant_reply = NULL,
                               merchant_replied_at = NULL, created_at = ?, updated_at = ? WHERE id = ?""",
                     (actor.user_id, rating, body, is_demo, now, now, rid))
    else:
        rid = conn.execute(
            """INSERT INTO reviews(order_id, restaurant_id, user_id, rating, body, is_demo, status, created_at, updated_at)
               VALUES (?,?,?,?,?,?,'visible',?,?)""", (o["id"], o["restaurant_id"], actor.user_id, rating, body, is_demo, now, now)).lastrowid
    events.emit(conn, "review.created", restaurant_id=o["restaurant_id"], payload={"review_id": rid, "rating": rating})
    audit.audit(conn, "review.create", actor_user_id=actor.user_id, target_type="review", target_id=rid, detail={"order_id": o["public_id"]})
    return {"review": to_api(_get(conn, rid), actor.user_id, o["public_id"])}


def _mine(conn, actor, review_id: int):
    r = _get(conn, review_id)
    if not r or r["status"] == "deleted" or r["user_id"] != actor.user_id:
        raise errors.not_found("리뷰를 찾을 수 없어요")
    return r


def update(conn, actor, review_id: int, patch: dict) -> dict:
    r = _mine(conn, actor, review_id)
    rating = _check_rating(patch["rating"]) if "rating" in patch else r["rating"]
    body = _clean_body(patch["body"]) if "body" in patch else r["body"]
    conn.execute("UPDATE reviews SET rating = ?, body = ?, updated_at = ? WHERE id = ?", (rating, body, clock.now_iso(), review_id))
    audit.audit(conn, "review.update", actor_user_id=actor.user_id, target_type="review", target_id=review_id)
    return {"review": to_api(_get(conn, review_id), actor.user_id, r["order_public_id"])}


def delete(conn, actor, review_id: int) -> dict:
    _mine(conn, actor, review_id)
    conn.execute("UPDATE reviews SET status = 'deleted', updated_at = ? WHERE id = ?", (clock.now_iso(), review_id))
    audit.audit(conn, "review.delete", actor_user_id=actor.user_id, target_type="review", target_id=review_id)
    return {"ok": True}
