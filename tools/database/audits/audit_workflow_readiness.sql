\set ON_ERROR_STOP on
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
DO $$ BEGIN
 IF current_database() <> 'interndn_phase6_runtime' OR inet_server_port() <> 5433 OR current_user <> 'interndn_migrator' OR current_setting('transaction_read_only') <> 'on' THEN RAISE EXCEPTION 'Wrong audit environment'; END IF;
END $$;
SELECT current_database(), current_user, inet_server_port(), current_setting('transaction_read_only');
SELECT role,status,is_active,count(*) FROM accounts_user GROUP BY 1,2,3 ORDER BY 1,2,3;
SELECT status,count(*) FROM companies_companyprofile GROUP BY 1;
SELECT status,count(*) FROM opportunities_opportunity GROUP BY 1;
SELECT count(*) AS legal_documents FROM companies_legaldocument;
SELECT count(*) AS current_cv FROM students_studentcv WHERE is_current;
SELECT count(*) AS publicly_visible FROM opportunities_opportunity o JOIN companies_companyprofile c ON c.id=o.company_id JOIN accounts_user u ON u.id=c.user_id WHERE o.status='PUBLISHED' AND c.status='VERIFIED' AND u.status='ACTIVE' AND (o.deadline IS NULL OR o.deadline>=CURRENT_DATE);
SELECT count(*) AS incomplete_drafts FROM opportunities_opportunity o WHERE o.status='DRAFT' AND (btrim(o.title)='' OR btrim(o.description)='' OR btrim(o.location)='' OR o.mode IS NULL OR o.position_id IS NULL OR o.slots IS NULL OR o.hours_per_week IS NULL OR o.deadline IS NULL OR o.deadline<CURRENT_DATE OR NOT EXISTS (SELECT 1 FROM opportunities_opportunityrequirement r WHERE r.opportunity_id=o.id) OR NOT EXISTS (SELECT 1 FROM schedules_workschedule w WHERE w.opportunity_id=o.id));
SELECT (SELECT count(*) FROM applications_application) AS applications,(SELECT count(*) FROM applications_applicationhistory) AS histories,(SELECT count(*) FROM notifications_notification) AS notifications;
COMMIT;
\echo WORKFLOW_AUDIT_PASS
