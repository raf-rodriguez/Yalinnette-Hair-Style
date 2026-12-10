"""Inventory ledger is append-only at the database level (corrections are new ADJUSTMENT movements)."""
from django.db import migrations

SQL = """
DROP TRIGGER IF EXISTS inventory_movement_append_only ON inventory_inventorymovement;
CREATE TRIGGER inventory_movement_append_only BEFORE UPDATE OR DELETE ON inventory_inventorymovement
  FOR EACH ROW EXECUTE FUNCTION yb_reject_mutation();
"""
REVERSE = "DROP TRIGGER IF EXISTS inventory_movement_append_only ON inventory_inventorymovement;"


class Migration(migrations.Migration):
    dependencies = [("inventory", "0001_initial"), ("audit", "0002_append_only_trigger")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
