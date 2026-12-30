from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_address_district"),
    ]

    operations = [
        migrations.RunSQL(
            sql=(
                "SELECT setval("
                "pg_get_serial_sequence('core_address', 'id'), "
                "GREATEST(COALESCE((SELECT MAX(id) FROM core_address), 1), 1), "
                "(SELECT COUNT(*) > 0 FROM core_address)"
                ");"
            ),
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
