# M4 local acceptance and later activation

FastAPI accepts four POST job requests. Configure CRON_SECRET on the backend. Without a nonempty matching X-Cron-Secret, execution is rejected. The default observation source has no data. To operate a local fixture set OFFLINE_VENUE_DIRECTORY to a directory containing YYYY-MM-DD.html for Saturday and Sunday. Each normalized fixture has one table per data-field (POLO 1–4), and 24 consecutive td elements from 12:00 Bangkok at 15-minute intervals. Each td has an offset-aware data-start timestamp and exactly one availability class (reserve or noreserve). Missing files, cells or classifications yield unknown availability. These fixture attributes require verification against an actual permitted venue response.

CANDIDATE_TTL defaults to 15 minutes, BOOKING_INCREMENT to 30 minutes, LEAD_MINUTES to zero. The approved TARGET_START is 13:00 Asia/Bangkok within the 12:00–18:00 weekend window. Equal durations prefer Saturday, then the kickoff closest to 13:00. Admin chooses remaining ties. LEAD_MINUTES=0 still excludes starts at or before the current time. Match-day new bookings require Admin approval. An operator-prepared legacy session retains its UUID. Review any overlapping undated or ambiguous legacy sessions before introducing weekly initialization.

## Scheduler template for separate approval

The following SQL is a deployment template, separate from Alembic. The job names and times are in GMT. The quarter-hour trigger also checks the critical escalation stages. Confirm the Vault API URL is the intended HTTPS Railway service and the Vault secret matches the backend. Restrict access to Vault, Cron and pg_net administration. The HTTP function and Vault pattern are documented in [Supabase scheduling](https://supabase.com/docs/guides/functions/schedule-functions).

```sql
SELECT cron.schedule('football-ops-' || job, expression, format($command$
  SELECT net.http_post(
    url := rtrim((SELECT decrypted_secret FROM vault.decrypted_secrets
                   WHERE name = 'football_ops_api_url'), '/') || %L,
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'X-Cron-Secret', (SELECT decrypted_secret FROM vault.decrypted_secrets
                        WHERE name = 'football_ops_cron_secret')),
    body := '{}'::jsonb,
    timeout_milliseconds := 30000
  );
$command$, '/internal/jobs/' || job))
FROM (VALUES
  ('weekly-initialization', '0 2 * * 0'),
  ('availability-check', '*/15 * * * *'),
  ('daily-review', '0 2 * * *'),
  ('wednesday-review', '0 15 * * 3')
) AS schedules(job, expression);
```

## Monitoring and recovery

Inspect football_ops.job_execution_logs by run_key, then compare attempts, started_at, finished_at and error_summary with Cron and pg_net HTTP outcomes. ACCEPTED records durable admission. An active row lock distinguishes running work. A retry can take over after process interruption. COMPLETED records committed business work. A later successful sweep marks abandoned earlier receipts for the same job RECOVERED using the actual recovery time. Weekly initialization covers only its own week. An older outstanding weekly-initialization receipt stays visible for operator investigation. On failure, restore the missing provider input or backend dependency and invoke the named job again. Session locks, unique week and task constraints, transactional booking events and unique escalation keys handle overlap. Investigate stale receipts even if Cron reports successful enqueue.

At and after Thursday 00:00 the Admin must verify actual terms with the venue. A late sweep records the missed cutoff. The booking remains confirmed until the assignee records the actual result. The local in-app alerts are visible on Admin/assigned Avatar work screens. Background and out-of-app receipt under real device/network conditions still require operational validation.

Before going live, obtain separate owner approval for release and migration, validate Railway connectivity and backup/recovery, agree venue permission, request rate, increments, fees and old-slot release, then verify the real read-only adapter and critical notification delivery. Live polling, real delivery and Cron activation require explicit authorization. M4's default runtime has no network venue adapter.
