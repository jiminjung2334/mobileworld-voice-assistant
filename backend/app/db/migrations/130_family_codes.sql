-- 구성원별로 계속 쓰는 가족 번호(D41, T047 backend-engineer). 새 표만 만든다 — 기존 표·데이터는 그대로(초대 번호 invites 도 호환을 위해 남는다).
-- 번호 원문은 저장하지 않는다:
--   code_hmac = 서버 비밀값(BM_SECRET_KEY)으로 만든 찾기용 HMAC(번호 입력 때 이 값으로 찾는다)
--   code_enc  = 같은 비밀값에서 파생한 키로 암호화한 값(보호자가 번호를 다시 볼 때만 서버가 푼다). 무효가 되면 '' 로 지운다.
-- 구성원마다 쓸 수 있는 번호는 하나(revoked_at IS NULL 인 줄 1개). 같은 시점에 다른 구성원과 같은 번호는 없다(code_hmac 유일).
CREATE TABLE IF NOT EXISTS family_codes (
  id                 INTEGER PRIMARY KEY,
  family_id          INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
  member_id          INTEGER NOT NULL REFERENCES family_members(id) ON DELETE CASCADE,
  code_hmac          TEXT NOT NULL,
  code_enc           TEXT NOT NULL,
  created_by_user_id INTEGER REFERENCES users(id),
  created_at         TEXT NOT NULL,
  revoked_at         TEXT,
  revoked_reason     TEXT,              -- rotated | unlinked | key_changed
  last_used_at       TEXT,
  use_count          INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_family_codes_one_active ON family_codes(member_id) WHERE revoked_at IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_family_codes_active_hmac ON family_codes(code_hmac) WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_family_codes_member ON family_codes(member_id);
