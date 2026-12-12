# Sourced by backup.sh and offsite-backup.sh: records each step in the platform database (settings key
# "backup_status") so the admin dashboard can show progress, the last good backup and every restore point.
#   report <local|offsite> <running|ok|failed|not_set_up> "<what is happening>" [snapshot] [size]
#   report_local_copies                  list the copies kept in $DEST (one entry per day)
#   report_restore_points "<json>"       the output of `restic snapshots --json`
# Reporting never stops a backup: if the database is down, the step is only logged.

DB_CONTAINER="${DB_CONTAINER:-tpekl4rkwdq5jpsh8j7os3ad}"
DB_USER="${DB_USER:-Kito}"
DB_NAME="${DB_NAME:-Kitodatabase}"

_psql() {
    [ "${BACKUP_REPORT:-1}" = 1 ] || return 0
    docker exec -i "$DB_CONTAINER" psql -q -U "$DB_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 "$@" >/dev/null 2>&1
}

report() {
    _psql -v kind="$1" -v state="$2" -v detail="$3" -v snapshot="${4:-}" -v size="${5:-}" <<'SQL' \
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
    -- Finished runs (good or not) go in a history list, newest first, 40 kept.
    || CASE WHEN :'state' IN ('ok', 'failed') THEN jsonb_build_object('history', (
            SELECT coalesce(jsonb_agg(e ORDER BY n), '[]'::jsonb) FROM jsonb_array_elements(
                jsonb_build_array(jsonb_build_object('kind', :'kind', 'state', :'state', 'detail', :'detail',
                                                     'started_at', value -> :'kind' -> 'started_at', 'finished_at', now()))
                || coalesce(value -> 'history', '[]'::jsonb)) WITH ORDINALITY AS t(e, n) WHERE n <= 40))
            ELSE '{}'::jsonb END
WHERE key = 'backup_status';
SQL
}

# One entry per day kept in $DEST: {"day", "files": {"db": bytes, "mail": ..., "dkim": ..., "webmail": ...}}.
report_local_copies() {
    json="["
    for day in $(ls "$DEST" | sed -n 's/^db-\([0-9-]*\)\.dump$/\1/p' | sort -r); do
        parts=""
        for kind in db:dump mail:tar.gz dkim:tar.gz webmail:tar.gz; do
            f="$DEST/${kind%%:*}-$day.${kind#*:}"
            [ -f "$f" ] && parts="$parts\"${kind%%:*}\":$(stat -c %s "$f"),"
        done
        json="$json{\"day\":\"$day\",\"files\":{${parts%,}}},"
    done
    json="${json%,}]"
    _psql -v items="$json" <<'SQL' || echo "(could not record local copies)" >&2
UPDATE settings SET value = jsonb_set(value, '{local}', coalesce(value -> 'local', '{}'::jsonb)
    || jsonb_build_object('items', :'items'::jsonb)) WHERE key = 'backup_status';
SQL
}

# Restic's snapshot list, reduced to what the dashboard shows, newest first.
report_restore_points() {
    _psql -v raw="$1" <<'SQL' || echo "(could not record restore points)" >&2
UPDATE settings SET value = jsonb_set(value, '{offsite}', coalesce(value -> 'offsite', '{}'::jsonb)
    || jsonb_build_object('items', (
        SELECT coalesce(jsonb_agg(jsonb_build_object(
            'id', left(s ->> 'id', 8), 'time', s ->> 'time', 'tags', s -> 'tags',
            'files', s -> 'summary' -> 'total_files_processed', 'bytes', s -> 'summary' -> 'total_bytes_processed',
            'uploaded', s -> 'summary' -> 'data_added_packed') ORDER BY s ->> 'time' DESC), '[]'::jsonb)
        FROM jsonb_array_elements(:'raw'::jsonb) AS s)))
WHERE key = 'backup_status';
SQL
}
