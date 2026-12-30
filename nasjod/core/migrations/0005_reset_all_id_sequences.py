from django.db import migrations


RESET_SEQUENCES_SQL = """
DO $$
DECLARE
    r record;
    seq text;
BEGIN
    FOR r IN
        SELECT c.oid::regclass AS table_name, a.attname AS column_name
        FROM pg_class c
        JOIN pg_attribute a ON a.attrelid = c.oid
        WHERE c.relkind = 'r'
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND pg_get_serial_sequence(c.oid::regclass::text, a.attname) IS NOT NULL
    LOOP
        seq := pg_get_serial_sequence(r.table_name::text, r.column_name);
        EXECUTE format(
            'SELECT setval(%L, GREATEST(COALESCE((SELECT MAX(%I) FROM %s), 1), 1), (SELECT COUNT(*) > 0 FROM %s))',
            seq, r.column_name, r.table_name::text, r.table_name::text
        );
    END LOOP;
END $$;
"""


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0004_reset_address_id_sequence"),
    ]

    operations = [
        migrations.RunSQL(
            sql=RESET_SEQUENCES_SQL,
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
