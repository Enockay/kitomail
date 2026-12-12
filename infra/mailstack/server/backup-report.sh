# Sourced by backup.sh and offsite-backup.sh: records each step in the platform database (settings key
# "backup_status") so the admin dashboard can show progress and the last good backup.
#   report <local|offsite> <running|ok|failed|not_set_up> "<what is happening>" [snapshot] [size]
# Reporting never stops a backup: if the database is down, the step is only logged.

DB_CONTAINER="${DB_CONTAINER:-tpekl4rkwdq5jpsh8j7os3ad}"
DB_USER="${DB_USER:-Kito}"
DB_NAME="${DB_NAME:-Kitodatabase}"

report() {
    [ "${BACKUP_REPORT:-1}" = 1 ] || return 0
    docker exec -i "$DB_CONTAINER" psql -q -U "$DB_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 \
        -v kind="$1" -v state="$2" -v detail="$3" -v snapshot="${4:-}" -v size="${5:-}" >/dev/null 2>&1 <<'SQL' \
        || echo "(could not record backup status: $1 $2)" >&2
INSERT INTO settings (key, value, updated_at) VALUES ('backup_status', '{}'::jsonb, now()) ON CONFLICT (key) DO NOTHING;
UPDATE settings SET updated_at = now(), value = value || jsonb_build_object(:'kind',
    coalesce(value -> :'kind', '{}'::jsonb) || jsonb_build_object(
        'state', :'state', 'detail', :'detail', 'at', now(),
        'started_at', CASE WHEN :'state' = 'running' AND coalesce(value -> :'kind' ->> 'state', '') <> 'running'
                           THEN to_jsonb(now()) ELSE coalesce(value -> :'kind' -> 'started_at', 'null') END)
    || CASE WHEN :'state' = 'ok' THEN jsonb_build_object('last_ok_at', now(), 'snapshot', nullif(:'snapshot', ''),
                                                         'size', nullif(:'size', ''))
            WHEN :'state' = 'failed' THEN jsonb_build_object('last_failed_at', now())
            ELSE '{}'::jsonb END)
WHERE key = 'backup_status';
SQL
}
