from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("applications", "0002_append_only")]

    operations = [
        # Install the new constraint before removing the old one.
        migrations.AddConstraint(
            model_name="application",
            constraint=models.UniqueConstraint(
                fields=("student", "opportunity"),
                condition=~models.Q(status="WITHDRAWN"),
                name="application_student_opp_current_uq",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="application",
            name="application_student_opp_uq",
        ),
    ]
