"""Database-level protection: audit log rows can never be updated or deleted (even with raw SQL from the app user)."""
from django.db import migrations

SQL = """
CREATE OR REPLACE FUNCTION yb_reject_mutation() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'table % is append-only', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS audit_auditlog_append_only ON audit_auditlog;
CREATE TRIGGER audit_auditlog_append_only BEFORE UPDATE OR DELETE ON audit_auditlog
  FOR EACH ROW EXECUTE FUNCTION yb_reject_mutation();
"""
REVERSE = "DROP TRIGGER IF EXISTS audit_auditlog_append_only ON audit_auditlog;"


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
