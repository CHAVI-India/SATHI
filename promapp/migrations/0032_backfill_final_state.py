from django.db import migrations


def backfill_state(apps, schema_editor):
    # Every pre-existing QuestionnaireSubmission is a historical final
    # submission (they all had a submission_date and fed production data
    # flows). The new default is 'in_progress', so set the state explicitly.
    QS = apps.get_model('promapp', 'QuestionnaireSubmission')
    QS.objects.all().update(submission_state='final')


class Migration(migrations.Migration):
    dependencies = [
        ('promapp', '0031_questionnairesubmission_current_question_and_more'),
    ]
    operations = [
        migrations.RunPython(backfill_state, migrations.RunPython.noop),
    ]
