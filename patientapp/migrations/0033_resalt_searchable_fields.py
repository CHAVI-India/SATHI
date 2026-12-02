"""
Re-hash the searchable index under the now-mandatory SECURED_FIELDS_HASH_SALT.

Historically SECURED_FIELDS_HASH_SALT was unset, so the stored searchable
section was a plain unsalted SHA-256 of the plaintext (security audit F16).
After the settings change, all new writes use the salt; this migration
rewrites the stored hash section of the six legacy searchable columns so
exact-match lookups keep working.

Column format: <Fernet token><separator><sha256 hex>. The Fernet part is
left untouched; the new hash is sha256(plaintext_bytes + salt) — exactly
what django-secured-fields computes on save (see
secured_fields.mixins.EncryptedMixin.get_db_prep_save), so
decrypted-then-rehashed values match future lookups.

NOTE: this Django version applies field from_db_value to values_list(), so
the raw stored values are read with a plain SQL SELECT (raw SQL also keeps
the migration explicit about what it rewrites).

Idempotent: recomputing the hash of the decrypted value is stable.

Requires DJANGO_SECURED_FIELDS_HASH_SALT to be set in the environment
(before `manage.py migrate`), per the fail-closed settings.
"""
from django.db import migrations, connection

SEARCHABLE_FIELDS = [
    ('patientapp_patient', 'name'),
    ('patientapp_patient', 'patient_id'),
    ('patientapp_patient', 'date_of_registration'),
    ('patientapp_diagnosis', 'date_of_diagnosis'),
    ('patientapp_treatment', 'date_of_start_of_treatment'),
    ('patientapp_treatment', 'date_of_end_of_treatment'),
]


def _resalt(apps, schema_editor):
    from secured_fields.fernet import get_fernet
    from secured_fields.mixins import EncryptedMixin
    from secured_fields.utils import hash_with_salt

    separator = EncryptedMixin.separator
    fernet = get_fernet()
    with connection.cursor() as cursor:
        for table, field in SEARCHABLE_FIELDS:
            cursor.execute(
                f'SELECT "id", "{field}" FROM "{table}" '
                f'WHERE "{field}" IS NOT NULL')
            count = 0
            skipped = 0
            for obj_id, raw in cursor.fetchall():
                raw = str(raw)
                if separator not in raw:
                    skipped += 1
                    continue
                encrypted_part, _, _old_hash = raw.partition(separator)
                try:
                    plaintext = fernet.decrypt(encrypted_part.encode())
                except Exception:
                    # Encrypted with a key not in SECURED_FIELDS_KEY (e.g. mid-
                    # rotation): leave the row as-is and report it.
                    skipped += 1
                    continue
                value_str = plaintext.decode() if isinstance(plaintext, bytes) else str(plaintext)
                cursor.execute(
                    f'UPDATE "{table}" SET "{field}" = %s WHERE "id" = %s',
                    [f'{encrypted_part}{separator}{hash_with_salt(value_str)}', obj_id])
                count += 1
            print(f'resalted {count} rows ({skipped} skipped): {table}.{field}')


def _noop(apps, schema_editor):
    # No safe reverse: the old unsalted hashes are not derivable from the new
    # ones. Reverting requires restoring a database backup.
    raise RuntimeError(
        'Reverse migration not supported: re-salt is one-way. Restore from a '
        'pre-migration backup if you must roll back.'
    )


class Migration(migrations.Migration):

    dependencies = [
        ('patientapp', '0032_redcapfieldtoitemmapping_response_transform'),
    ]

    operations = [
        migrations.RunPython(_resalt, reverse_code=migrations.RunPython.noop,
                             elidable=True),
    ]
