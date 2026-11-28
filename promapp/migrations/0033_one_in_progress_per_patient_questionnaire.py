from django.db import migrations, models


class Migration(migrations.Migration):
    """Add the partial unique constraint.

    Must run AFTER 0032_backfill_final_state: at that point no row is
    'in_progress' anymore, so the constraint is trivially satisfied on
    existing data. (Adding it in 0031, before the backfill, would fail on
    any patient_questionnaire with >=2 historical submissions.)
    """

    dependencies = [
        ('promapp', '0032_backfill_final_state'),
    ]
    operations = [
        migrations.AddConstraint(
            model_name='questionnairesubmission',
            constraint=models.UniqueConstraint(
                condition=models.Q(('submission_state', 'in_progress')),
                fields=('patient_questionnaire',),
                name='one_in_progress_per_patient_questionnaire'),
        ),
    ]
