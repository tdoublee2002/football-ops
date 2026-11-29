-- Read-only schedule inventory, in GMT. This file does not register jobs.
SELECT * FROM (VALUES
    ('notification-delivery', '* * * * *', '/internal/jobs/notification-delivery'),
    ('notification-cleanup', '10 18 * * *', '/internal/jobs/notification-cleanup')
) AS plans(job, expression, path);
